"""Dry-run validation and mapping of a payload to the Clarity import contract."""

from __future__ import annotations

import re
from datetime import date, datetime, timezone
from enum import Enum
from typing import Any

from ..schemas.clarity import (
    ClarityValidationIssue,
    ClarityValidationResult,
    DemandPayload,
)
from ..schemas.common import ReviewStatus
from .reference_data import clarity_field_mapping


def _get_source_value(payload: DemandPayload, source: str) -> Any:
    target: Any = payload
    if source.startswith("triage."):
        target = payload.clarity_demand.triage
        source = source.split(".", 1)[1]
    elif source.startswith("financial_forecast."):
        target = payload.clarity_demand.financial_forecast
        source = source.split(".", 1)[1]
    else:
        target = payload.clarity_demand
    for part in source.split("."):
        if isinstance(target, dict):
            target = target.get(part)
        else:
            target = getattr(target, part, None)
        if target is None:
            return None
    return target


def _serialized(value: Any) -> Any:
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, (date, datetime)):
        return value.isoformat()
    return value


def _issue(
    field: str,
    code: str,
    message: str,
    *,
    severity: str = "error",
) -> ClarityValidationIssue:
    return ClarityValidationIssue(
        field=field,
        code=code,
        message=message,
        severity=severity,  # type: ignore[arg-type]
    )


def validate_clarity_payload(
    payload: DemandPayload,
    *,
    mapping: dict[str, Any] | None = None,
) -> ClarityValidationResult:
    """Validate a payload against the Clarity mapping and build a dry-run record."""
    document = mapping or clarity_field_mapping()
    fields: dict[str, dict[str, Any]] = document.get("fields", {})
    lookups: dict[str, dict[str, str]] = document.get("lookups", {})
    formats: dict[str, str] = document.get("formats", {})
    line_mapping: dict[str, str] = document.get("resource_line_mapping", {})
    errors: list[ClarityValidationIssue] = []
    warnings: list[ClarityValidationIssue] = []
    mapped_record: dict[str, Any] = {}

    for source, spec in fields.items():
        target = spec["target"]
        value = _get_source_value(payload, source)
        required = bool(spec.get("required"))

        if value is None or value == "" or value == []:
            if required:
                errors.append(
                    _issue(
                        source,
                        "required_field_missing",
                        f"Clarity field {target} ({spec.get('clarity_field_id')}) "
                        "requires a value.",
                    )
                )
            continue

        transform = spec.get("transform")
        if transform == "list":
            item_field = spec.get("item_field", "id")
            items = []
            for item in value:
                if isinstance(item, dict):
                    items.append(item.get(item_field))
                else:
                    items.append(_serialized(getattr(item, item_field, None)))
            if not items or any(item in (None, "") for item in items):
                errors.append(
                    _issue(
                        source,
                        "list_item_missing",
                        f"Every item mapped to {target} needs a '{item_field}' value.",
                    )
                )
            else:
                mapped_record[target] = items
            continue

        if transform == "resource_lines":
            lines = []
            for index, resource in enumerate(value):
                line = {
                    target_key: _serialized(getattr(resource, source_key, None))
                    for source_key, target_key in line_mapping.items()
                }
                if not line.get("role"):
                    errors.append(
                        _issue(
                            f"{source}[{index}].role",
                            "resource_role_missing",
                            "Every Clarity resource line needs a role.",
                        )
                    )
                lines.append(line)
            mapped_record[target] = lines
            continue

        serialized = _serialized(value)
        lookup_name = spec.get("lookup")
        if lookup_name:
            code = lookups.get(lookup_name, {}).get(str(serialized))
            if code is None:
                errors.append(
                    _issue(
                        source,
                        "unknown_lookup_code",
                        f"Value '{serialized}' has no '{lookup_name}' lookup code.",
                    )
                )
                continue
            mapped_record[target] = code
            continue

        format_name = spec.get("format")
        if format_name:
            pattern = formats.get(format_name)
            if pattern and not re.fullmatch(pattern, str(serialized)):
                errors.append(
                    _issue(
                        source,
                        "invalid_format",
                        f"Value '{serialized}' does not match the Clarity "
                        f"{format_name} format.",
                    )
                )
                continue

        mapped_record[target] = serialized

    finance = payload.clarity_demand.financial_forecast
    if not (finance.capex or finance.opex or finance.benefit):
        errors.append(
            _issue(
                "financial_forecast",
                "financial_amount_missing",
                "At least one financial amount (capex, opex or benefit) is required.",
            )
        )

    completeness = payload.clarity_demand.completeness
    if completeness.missing_fields:
        warnings.append(
            _issue(
                "completeness.missing_fields",
                "completeness_missing_fields",
                "Payload still has missing required fields: "
                + ", ".join(completeness.missing_fields),
                severity="warning",
            )
        )
    for item in completeness.follow_up_brief:
        warnings.append(
            _issue(
                item.field,
                "ambiguous_or_unconfirmed",
                f"{item.question} {item.reason or ''}".strip(),
                severity="warning",
            )
        )
    if payload.review.status != ReviewStatus.APPROVED:
        warnings.append(
            _issue(
                "review.status",
                "not_approved",
                "Payload is not PMO-approved yet; it is not ready for import.",
                severity="warning",
            )
        )
    if payload.review.waiver_applied:
        warnings.append(
            _issue(
                "review.waiver_reason",
                "waiver_applied",
                f"Accepted with analyst waiver: {payload.review.waiver_reason}",
                severity="warning",
            )
        )

    valid = not errors
    return ClarityValidationResult(
        demand_id=payload.meta.demand_id,
        validation_status="valid" if valid else "invalid",
        ready_for_import=valid
        and payload.review.status == ReviewStatus.APPROVED,
        review_status=payload.review.status,
        mapping_version=str(document.get("mapping_version", "1.0.0")),
        mapping_source=str(
            document.get("source", "app/data/clarity_field_mapping.json")
        ),
        schema_source=payload.meta.schema_source,
        checked_at=datetime.now(timezone.utc),
        mapped_record=mapped_record,
        errors=errors,
        warnings=warnings,
    )
