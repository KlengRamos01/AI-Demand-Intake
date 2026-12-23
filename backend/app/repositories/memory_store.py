"""In-memory demand store for v1 (no database)."""

from __future__ import annotations

import threading
from datetime import datetime, timezone

from ..schemas.clarity import (
    Completeness,
    DemandPayload,
    FollowUpItem,
    TierDecision,
)
from ..schemas.common import (
    TIER_ACTIONS,
    TIER_LABELS,
    AuditEntry,
    OverrideReasonCode,
    ReviewStatus,
    Tier,
)
from ..schemas.intake import DemandEdits
from ..services.completeness import reassess_completeness
from ..services.scorer import compute_score


class ApprovalBlockedError(Exception):
    """The review gate refused acceptance; the payload remains pending."""

    def __init__(
        self,
        *,
        code: str,
        message: str,
        missing_fields: list[str] | None = None,
        follow_up_brief: list[FollowUpItem] | None = None,
    ) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.missing_fields = missing_fields or []
        self.follow_up_brief = follow_up_brief or []


class ApprovalValidationError(Exception):
    """The approval request is missing a required analyst decision field."""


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

        if edits.ratings is not None:
            ratings = demand.ratings
            ratings_changed = False
            for name in ("impact", "urgency", "effort"):
                new_rating = getattr(edits.ratings, name)
                if getattr(ratings, name) != new_rating:
                    setattr(ratings, name, new_rating)
                    changed.append(f"ratings.{name}")
                    ratings_changed = True
            if ratings_changed:
                demand.priority_score = compute_score(
                    ratings.impact.value,
                    ratings.urgency.value,
                    ratings.effort.value,
                )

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

    @staticmethod
    def _record_blocked(
        stored: DemandPayload,
        *,
        now: datetime,
        actor: str,
        code: str,
        message: str,
    ) -> DemandPayload:
        """Record a refused acceptance on the stored payload without edits."""
        blocked = stored.model_copy(deep=True)
        blocked.clarity_demand.audit_log.append(
            AuditEntry(
                timestamp=now,
                actor=actor,
                action="approval_blocked",
                notes=f"{message} (code: {code}).",
            )
        )
        return blocked

    def approve(
        self,
        demand_id: str,
        approved_by: str,
        confirmed_tier: Tier | None = None,
        notes: str | None = None,
        confirmed_values: DemandEdits | None = None,
        override_reason_code: OverrideReasonCode | None = None,
        waiver_reason: str | None = None,
    ) -> DemandPayload:
        with self._lock:
            stored = self._items[demand_id]
            if stored.review.status == ReviewStatus.APPROVED:
                return stored

            payload = stored.model_copy(deep=True)
            now = datetime.now(timezone.utc)
            changed: list[str] = []

            if confirmed_values is not None:
                changed = self._apply_edits(payload, confirmed_values)
                payload.clarity_demand.completeness = reassess_completeness(
                    payload.clarity_demand,
                    payload.clarity_demand.completeness,
                )

            completeness: Completeness = payload.clarity_demand.completeness
            recommended_tier = payload.clarity_demand.triage.tier

            # Hard gate: missing required fields cannot be waived.
            if completeness.missing_fields:
                message = (
                    "Cannot accept: required Clarity fields are still missing: "
                    + ", ".join(completeness.missing_fields)
                    + "."
                )
                self._items[demand_id] = self._record_blocked(
                    stored,
                    now=now,
                    actor=approved_by,
                    code="required_fields_missing",
                    message=message,
                )
                raise ApprovalBlockedError(
                    code="required_fields_missing",
                    message=message,
                    missing_fields=completeness.missing_fields,
                    follow_up_brief=completeness.follow_up_brief,
                )

            # Ambiguous or unconfirmed values need an explicit analyst waiver.
            waiver_text = (waiver_reason or "").strip()
            waiver_applied = bool(completeness.follow_up_brief)
            if waiver_applied and not waiver_text:
                fields = [item.field for item in completeness.follow_up_brief]
                message = (
                    "Cannot accept: ambiguous or unconfirmed fields require a "
                    "waiver reason: " + ", ".join(fields) + "."
                )
                self._items[demand_id] = self._record_blocked(
                    stored,
                    now=now,
                    actor=approved_by,
                    code="waiver_required",
                    message=message,
                )
                raise ApprovalBlockedError(
                    code="waiver_required",
                    message=message,
                    follow_up_brief=completeness.follow_up_brief,
                )

            tier_changed = (
                confirmed_tier is not None and confirmed_tier != recommended_tier
            )
            if tier_changed and override_reason_code is None:
                message = (
                    "An override reason code is required when changing the "
                    f"recommended tier from {recommended_tier.value} to "
                    f"{confirmed_tier.value}."
                )
                self._items[demand_id] = self._record_blocked(
                    stored,
                    now=now,
                    actor=approved_by,
                    code="override_reason_required",
                    message=message,
                )
                raise ApprovalValidationError(message)

            ratings_corrected = any(
                field.startswith("ratings.") for field in changed
            )

            if confirmed_values is not None:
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

            if waiver_applied:
                waived_fields = ", ".join(
                    item.field for item in completeness.follow_up_brief
                )
                payload.clarity_demand.audit_log.append(
                    AuditEntry(
                        timestamp=now,
                        actor=approved_by,
                        action="approval_with_waiver",
                        notes=(
                            f"Analyst accepted remaining ambiguous/unconfirmed "
                            f"fields ({waived_fields}). Waiver reason: "
                            f"{waiver_text}"
                        ),
                    )
                )

            triage = payload.clarity_demand.triage
            if tier_changed:
                assert confirmed_tier is not None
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
                            f"Analyst set the tier to {confirmed_tier.value} "
                            f"from {recommended_tier.value} "
                            f"({override_reason_code.value})."
                        ),
                    )
                )

            payload.clarity_demand.tier_decision = TierDecision(
                recommended_tier=recommended_tier,
                confirmed_tier=triage.tier,
                overridden=tier_changed,
                override_reason_code=(
                    override_reason_code if tier_changed else None
                ),
                note=notes,
                ratings_corrected=ratings_corrected,
                corrected_fields=changed,
                recorded_by=approved_by,
                recorded_at=now,
            )

            triage.analyst_confirmation_required = False
            payload.review.status = ReviewStatus.APPROVED
            payload.review.approved_by = approved_by
            payload.review.approved_at = now
            payload.review.notes = notes
            payload.review.waiver_applied = waiver_applied
            payload.review.waiver_reason = waiver_text if waiver_applied else None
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
