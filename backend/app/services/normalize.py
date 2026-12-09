"""Turn a permissive draft into the strict public models."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date

from ..schemas.clarity import (
    FinancialForecast,
    Ratings,
    ResourceLine,
    StrategicObjectiveMatch,
)
from ..schemas.common import (
    ExtractionSource,
    Rating,
    RequestType,
    Requester,
)
from ..schemas.intake import IntakeRequest
from .dates import fiscal_period_for, parse_date_range
from .draft import DraftExtraction, DraftRatings, DraftResource
from .objectives import match_objectives
from .reference_data import strategic_objectives
from .scorer import clamp_rating, heuristic_ratings

CURRENCY_SYMBOLS = {"$": "USD", "€": "EUR", "£": "GBP", "₹": "INR"}
REQUEST_TYPE_ALIASES = {
    "new_capability": RequestType.NEW_CAPABILITY,
    "new": RequestType.NEW_CAPABILITY,
    "enhancement": RequestType.ENHANCEMENT,
    "enhance": RequestType.ENHANCEMENT,
    "compliance": RequestType.COMPLIANCE,
    "infrastructure": RequestType.INFRASTRUCTURE,
    "research": RequestType.RESEARCH,
    "other": RequestType.OTHER,
}


@dataclass(slots=True)
class NormalizedExtraction:
    title: str | None
    sponsor: str | None
    business_unit: str | None
    description: str | None
    request_type: RequestType
    start_date: date | None
    end_date: date | None
    requester: Requester | None
    finance: FinancialForecast
    resources: list[ResourceLine]
    objectives: list[StrategicObjectiveMatch]
    ratings: Ratings
    ambiguities: list[str]
    evidence: dict[str, str] = field(default_factory=dict)
    confidence: dict[str, float] = field(default_factory=dict)
    extraction_source: ExtractionSource = ExtractionSource.FALLBACK
    model: str | None = None
    warnings: list[str] = field(default_factory=list)


def _clean(value: str | None) -> str | None:
    if not value:
        return None
    cleaned = re.sub(r"\s+", " ", value).strip()
    return cleaned or None


def _parse_iso(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(value.strip()[:10])
    except ValueError:
        return None


def _as_float(value: float | None, default: float) -> float:
    try:
        return float(value) if value is not None else default
    except (TypeError, ValueError):
        return default


def _coerce_request_type(value: str | None) -> RequestType:
    if not value:
        return RequestType.OTHER
    key = re.sub(r"[\s-]+", "_", value.strip().lower())
    return REQUEST_TYPE_ALIASES.get(key, RequestType.OTHER)


def _normalize_currency(value: str | None) -> str:
    raw = (value or "USD").strip().upper()
    raw = CURRENCY_SYMBOLS.get(raw, raw)
    return raw[:3] if len(raw) >= 3 else "USD"


def _normalize_finance(
    draft, default_currency: str, anchor: date | None
) -> FinancialForecast:
    currency = _normalize_currency(draft.currency or default_currency)
    capex = max(0.0, _as_float(draft.capex, 0.0))
    opex = max(0.0, _as_float(draft.opex, 0.0))
    benefit = _as_float(draft.benefit, 0.0) if draft.benefit is not None else None
    if benefit is not None:
        benefit = max(0.0, benefit)

    explicit_fiscal = _clean(draft.fiscal_period)
    fiscal_period = (
        explicit_fiscal or fiscal_period_for(anchor) or fiscal_period_for(date.today())
    )
    has_amounts = bool(capex or opex or benefit)
    confidence = min(
        1.0,
        max(
            0.0,
            _as_float(
                draft.confidence, 0.75 if has_amounts else 0.2
            ),
        ),
    )
    unconfirmed = (
        not has_amounts
        or (explicit_fiscal is None and anchor is None)
        or confidence < 0.4
    )
    return FinancialForecast(
        currency=currency,
        fiscal_period=fiscal_period,
        capex=round(capex, 2),
        opex=round(opex, 2),
        benefit=round(benefit, 2) if benefit is not None else None,
        confidence=confidence,
        unconfirmed=unconfirmed,
    )


def _normalize_resources(resources: list[DraftResource]) -> list[ResourceLine]:
    lines: list[ResourceLine] = []
    for draft in resources:
        role = _clean(draft.role) or "Unspecified role"
        fte = draft.fte
        fte_min = (
            draft.fte_min
            if draft.fte_min is not None
            else (fte if fte is not None else 0.0)
        )
        fte_max = (
            draft.fte_max
            if draft.fte_max is not None
            else (fte if fte is not None else fte_min)
        )
        fte_min, fte_max = sorted([max(0.0, fte_min), max(0.0, fte_max)])

        duration = draft.duration_weeks
        duration_min = (
            draft.duration_weeks_min
            if draft.duration_weeks_min is not None
            else (duration if duration is not None else 0.0)
        )
        duration_max = (
            draft.duration_weeks_max
            if draft.duration_weeks_max is not None
            else (duration if duration is not None else duration_min)
        )
        duration_min, duration_max = sorted(
            [max(0.0, duration_min), max(0.0, duration_max)]
        )
        duration_min_i = int(round(duration_min))
        duration_max_i = int(round(duration_max))

        unconfirmed = (
            bool(draft.unconfirmed)
            or fte_max <= 0
            or duration_max_i <= 0
        )
        confidence = min(
            1.0,
            max(
                0.0,
                _as_float(
                    draft.confidence, 0.8 if not unconfirmed else 0.3
                ),
            ),
        )
        lines.append(
            ResourceLine(
                role=role,
                fte_min=round(fte_min, 2),
                fte_max=round(fte_max, 2),
                duration_weeks_min=duration_min_i,
                duration_weeks_max=duration_max_i,
                confidence=confidence,
                unconfirmed=unconfirmed,
            )
        )
    return lines


def _normalize_objectives(
    objective_ids: list[str], text: str
) -> list[StrategicObjectiveMatch]:
    by_id = {item["id"].upper(): item for item in strategic_objectives()}
    by_name = {item["name"].lower(): item for item in strategic_objectives()}
    matches: list[StrategicObjectiveMatch] = []
    seen: set[str] = set()

    for raw in objective_ids:
        for token in re.split(r"[,;]+", str(raw)):
            key = token.strip()
            if not key:
                continue
            objective = by_id.get(key.upper()) or by_name.get(key.lower())
            if objective and objective["id"] not in seen:
                seen.add(objective["id"])
                matches.append(
                    StrategicObjectiveMatch(
                        id=objective["id"],
                        name=objective["name"],
                        confidence=0.9,
                        rationale="Mapped by the extraction model.",
                    )
                )

    if not matches:
        matches = match_objectives(text)
    return matches[:3]


def _total_fte_weeks(resources: list[ResourceLine]) -> float:
    total = 0.0
    for resource in resources:
        fte = (resource.fte_min + resource.fte_max) / 2
        duration = (
            resource.duration_weeks_min + resource.duration_weeks_max
        ) / 2
        if duration <= 0:
            duration = 12
        total += fte * duration
    return total


def _normalize_ratings(
    draft: DraftRatings,
    resources: list[ResourceLine],
    objectives: list[StrategicObjectiveMatch],
    start: date | None,
    end: date | None,
    text: str,
    sponsor: str | None,
    finance: FinancialForecast,
) -> Ratings:
    fallback = heuristic_ratings(
        total_fte_weeks=_total_fte_weeks(resources),
        has_resources=bool(resources),
        objective_count=len(objectives),
        start=start,
        end=end,
        text=text,
        sponsor=sponsor,
        has_financial_value=bool(
            finance.capex or finance.opex or finance.benefit
        ),
    )
    impact = clamp_rating(_as_float(draft.impact, fallback.impact.value))
    urgency = clamp_rating(_as_float(draft.urgency, fallback.urgency.value))
    effort = clamp_rating(_as_float(draft.effort, fallback.effort.value))
    return Ratings(
        impact=Rating(
            value=impact,
            rationale=_clean(draft.impact_rationale) or fallback.impact.rationale,
        ),
        urgency=Rating(
            value=urgency,
            rationale=_clean(draft.urgency_rationale) or fallback.urgency.rationale,
        ),
        effort=Rating(
            value=effort,
            rationale=_clean(draft.effort_rationale) or fallback.effort.rationale,
        ),
    )


def _merge_requester(
    request: IntakeRequest, draft: DraftExtraction
) -> Requester | None:
    base = request.requester
    values = {
        "name": (base.name if base else None) or draft.requester_name,
        "email": (base.email if base else None) or draft.requester_email,
        "phone": (base.phone if base else None) or draft.requester_phone,
        "business_unit": (base.business_unit if base else None)
        or draft.business_unit,
    }
    if not any(values.values()):
        return None
    return Requester(**values)


def normalize(
    draft: DraftExtraction,
    request: IntakeRequest,
    source: ExtractionSource,
    model: str | None,
    warnings: list[str],
) -> NormalizedExtraction:
    """Normalise a draft into the strict models used by the payload."""
    title = _clean(draft.title)
    sponsor = _clean(draft.sponsor)
    business_unit = _clean(draft.business_unit)
    description = _clean(draft.description)
    request_type = _coerce_request_type(draft.request_type)

    start = _parse_iso(draft.requested_start_date)
    end = _parse_iso(draft.requested_end_date)
    if not start and not end:
        date_range = parse_date_range(request.raw_text)
        start, end = date_range.start, date_range.end

    requester = _merge_requester(request, draft)
    finance = _normalize_finance(
        draft.finance, request.currency, end or start
    )
    resources = _normalize_resources(draft.resources)
    objectives = _normalize_objectives(
        draft.strategic_objective_ids, request.raw_text
    )
    ratings = _normalize_ratings(
        draft.ratings,
        resources,
        objectives,
        start,
        end,
        request.raw_text,
        sponsor,
        finance,
    )

    return NormalizedExtraction(
        title=title,
        sponsor=sponsor,
        business_unit=business_unit,
        description=description,
        request_type=request_type,
        start_date=start,
        end_date=end,
        requester=requester,
        finance=finance,
        resources=resources,
        objectives=objectives,
        ratings=ratings,
        ambiguities=list(dict.fromkeys(draft.ambiguities)),
        evidence=dict(draft.evidence),
        confidence=dict(draft.field_confidence),
        extraction_source=source,
        model=model,
        warnings=list(warnings),
    )
