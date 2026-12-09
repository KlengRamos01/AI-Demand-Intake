"""In-memory demand store for v1 (no database)."""

from __future__ import annotations

import threading
from datetime import datetime, timezone

from ..schemas.clarity import DemandPayload
from ..schemas.common import (
    TIER_ACTIONS,
    TIER_LABELS,
    AuditEntry,
    ReviewStatus,
    Tier,
)
from ..schemas.intake import DemandEdits
from ..services.completeness import reassess_completeness


class InMemoryDemandStore:
    """Thread-safe store for generated payloads."""

    def __init__(self) -> None:
        self._items: dict[str, DemandPayload] = {}
        self._lock = threading.RLock()
        self._counter = 0

    def next_id(self) -> str:
        with self._lock:
            self._counter += 1
            year = datetime.now(timezone.utc).year
            return f"DEM-{year}-{self._counter:04d}"

    def save(self, payload: DemandPayload) -> DemandPayload:
        with self._lock:
            self._items[payload.meta.demand_id] = payload
        return payload

    def get(self, demand_id: str) -> DemandPayload | None:
        with self._lock:
            return self._items.get(demand_id)

    def list(self) -> list[DemandPayload]:
        with self._lock:
            return sorted(
                self._items.values(),
                key=lambda item: item.meta.created_at,
                reverse=True,
            )

    def clear(self) -> None:
        with self._lock:
            self._items.clear()
            self._counter = 0

    @staticmethod
    def _apply_edits(
        payload: DemandPayload, edits: DemandEdits
    ) -> list[str]:
        """Apply analyst corrections and return the changed field paths."""
        demand = payload.clarity_demand
        changed: list[str] = []

        for field in (
            "name",
            "description",
            "sponsor",
            "business_unit",
            "request_type",
            "requested_start_date",
            "requested_end_date",
        ):
            if field not in edits.model_fields_set:
                continue
            new_value = getattr(edits, field)
            if getattr(demand, field) != new_value:
                setattr(demand, field, new_value)
                changed.append(field)

        if edits.financial_forecast is not None:
            finance = demand.financial_forecast
            for field in edits.financial_forecast.model_fields_set:
                new_value = getattr(edits.financial_forecast, field)
                if getattr(finance, field) != new_value:
                    setattr(finance, field, new_value)
                    changed.append(f"financial_forecast.{field}")
            finance.unconfirmed = False

        if edits.resources is not None:
            old_resources = [resource.model_dump() for resource in demand.resources]
            new_resources = [
                resource.model_copy(update={"unconfirmed": False})
                for resource in edits.resources
            ]
            if [resource.model_dump() for resource in new_resources] != old_resources:
                changed.append("resources")
            demand.resources = new_resources

        return changed

    def approve(
        self,
        demand_id: str,
        approved_by: str,
        confirmed_tier: Tier | None = None,
        notes: str | None = None,
        confirmed_values: DemandEdits | None = None,
    ) -> DemandPayload:
        with self._lock:
            stored = self._items[demand_id]
            payload = stored.model_copy(deep=True)
            if payload.review.status == ReviewStatus.APPROVED:
                return payload

            now = datetime.now(timezone.utc)
            if confirmed_values is not None:
                changed = self._apply_edits(payload, confirmed_values)
                payload.clarity_demand.completeness = reassess_completeness(
                    payload.clarity_demand,
                    payload.clarity_demand.completeness,
                )
                payload.clarity_demand.audit_log.append(
                    AuditEntry(
                        timestamp=now,
                        actor=approved_by,
                        action=(
                            "values_corrected" if changed else "values_confirmed"
                        ),
                        notes=(
                            "Analyst corrected: " + ", ".join(changed) + "."
                            if changed
                            else "Analyst confirmed the extracted values."
                        ),
                    )
                )

            triage = payload.clarity_demand.triage
            if confirmed_tier is not None and confirmed_tier != triage.tier:
                triage.tier = confirmed_tier
                triage.tier_label = TIER_LABELS[confirmed_tier]
                triage.required_action = TIER_ACTIONS[confirmed_tier]
                triage.basis = "rule"
                triage.rationale = (
                    (triage.rationale or "")
                    + " Tier overridden by the PMO analyst."
                ).strip()
                payload.clarity_demand.audit_log.append(
                    AuditEntry(
                        timestamp=now,
                        actor=approved_by,
                        action="tier_overridden",
                        notes=(
                            f"Analyst set the tier to {confirmed_tier.value}."
                        ),
                    )
                )

            triage.analyst_confirmation_required = False
            payload.review.status = ReviewStatus.APPROVED
            payload.review.approved_by = approved_by
            payload.review.approved_at = now
            payload.review.notes = notes
            payload.clarity_demand.status = ReviewStatus.APPROVED
            payload.clarity_demand.audit_log.append(
                AuditEntry(
                    timestamp=now,
                    actor=approved_by,
                    action="pmo_approved",
                    notes=(
                        "Extracted values and tier accepted for mock Clarity "
                        "import. Nothing was submitted."
                    ),
                )
            )
            self._items[demand_id] = payload
            return payload


store = InMemoryDemandStore()
