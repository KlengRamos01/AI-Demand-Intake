"""Deterministic extraction used when the LLM is unavailable or incomplete."""

from __future__ import annotations

import re

from ..schemas.common import Requester, RequestType
from ..schemas.intake import IntakeRequest
from .dates import WORD_NUMBERS, find_duration, parse_date_range
from .draft import DraftExtraction, DraftFinance, DraftRatings, DraftResource
from .objectives import match_objectives
from .scorer import heuristic_ratings

# ---------------------------------------------------------------------------
# Text helpers
# ---------------------------------------------------------------------------


def _clean(value: str | None) -> str | None:
    if not value:
        return None
    cleaned = re.sub(r"\s+", " ", value).strip()
    return cleaned or None


def _first(pattern: str, text: str, flags: int = 0) -> str | None:
    match = re.search(pattern, text, flags)
    return match.group(1).strip() if match else None


def _sentence_around(text: str, position: int, width: int = 260) -> str:
    boundaries = ".;\n"
    start = max(text.rfind(char, 0, position) for char in boundaries) + 1
    ends = [text.find(char, position) for char in boundaries]
    valid = [end for end in ends if end != -1]
    end = min(valid) if valid else len(text)
    return text[start:end].strip()[:width]


def _duration_after(
    text: str, position: int, width: int = 220
) -> tuple[int, int] | None:
    """Find a duration after a resource mention, crossing line breaks."""
    ends = [text.find(char, position) for char in ";."]
    valid = [end for end in ends if end != -1]
    end = min(valid) if valid else min(len(text), position + width)
    return find_duration(text[position:end])


# ---------------------------------------------------------------------------
# Field extraction
# ---------------------------------------------------------------------------


def _extract_title(text: str) -> tuple[str | None, str, float]:
    for pattern in (
        r"(?im)^\s*subject\s*:\s*(.+)$",
        r"(?im)^\s*title\s*:\s*(.+)$",
        r"(?im)^\s*project\s*:\s*(.+)$",
    ):
        match = re.search(pattern, text)
        if not match:
            continue
        title = re.sub(r"^(re|fw|fwd)\s*:\s*", "", match.group(1), flags=re.I)
        title = _clean(title)
        if title:
            return title[:200], match.group(0).strip(), 0.9

    for line in text.splitlines():
        candidate = line.strip()
        if not candidate:
            continue
        if re.match(
            r"^(hi|hello|dear|good morning|good afternoon|team)\b",
            candidate,
            re.I,
        ):
            continue
        if re.match(
            r"^(subject|from|to|cc|sponsor|business unit|department|division|"
            r"request type|date|phone|tel)\s*:",
            candidate,
            re.I,
        ):
            continue
        candidate = _clean(candidate)
        if candidate:
            return candidate[:200], candidate[:200], 0.5
    return None, "", 0.0


def _extract_from(text: str) -> tuple[str | None, str | None]:
    match = re.search(r"(?im)^\s*from\s*:\s*(.+)$", text)
    if not match:
        return None, None
    line = match.group(1).strip()
    parts = re.split(r"\s*[,|]\s*|\s+-\s+", line, maxsplit=1)
    name = _clean(parts[0])
    business_unit = _clean(parts[1]) if len(parts) > 1 else None
    return name, business_unit


def _extract_sponsor(text: str) -> tuple[str | None, str, float]:
    match = re.search(
        r"(?im)^\s*(?:executive\s+sponsor|business\s+sponsor|sponsor)\s*:\s*(.+)$",
        text,
    )
    if match:
        return _clean(match.group(1)), match.group(0).strip(), 0.9
    return None, "", 0.0


def _extract_business_unit(
    text: str, from_bu: str | None, request: IntakeRequest
) -> tuple[str | None, str, float]:
    match = re.search(
        r"(?im)^\s*(?:business\s+unit|department|division)\s*:\s*(.+)$", text
    )
    if match:
        return _clean(match.group(1)), match.group(0).strip(), 0.9
    if from_bu:
        return from_bu, "", 0.7
    if request.requester and request.requester.business_unit:
        return request.requester.business_unit, "", 0.8
    return None, "", 0.0


def _extract_description(text: str) -> tuple[str | None, str, float]:
    match = re.search(
        r"(?is)(?:^|\n)\s*(?:description|background|context)\s*:\s*(.+?)"
        r"(?:\n\s*\n|\Z)",
        text,
    )
    if match:
        description = _clean(match.group(1))
        return (
            description[:1500] if description else None,
            (description or "")[:300],
            0.9,
        )

    lines: list[str] = []
    for line in text.splitlines():
        candidate = line.strip()
        if not candidate:
            continue
        if re.match(
            r"^(subject|from|to|cc|sponsor|business unit|department|division|"
            r"request type|date|phone|tel)\s*:",
            candidate,
            re.I,
        ):
            continue
        if re.match(r"^(hi|hello|dear|thanks|regards|best|kind regards)\b", candidate, re.I):
            continue
        lines.append(candidate)
    description = _clean(" ".join(lines))
    if not description:
        return None, "", 0.0
    return description[:1500], description[:300], 0.6


def _extract_request_type(text: str) -> tuple[RequestType, str]:
    explicit = re.search(r"(?im)^\s*request\s*type\s*:\s*(.+)$", text)
    if explicit:
        raw = explicit.group(1).strip()
        key = re.sub(r"[\s-]+", "_", raw.lower())
        mapping = {
            "new_capability": RequestType.NEW_CAPABILITY,
            "new": RequestType.NEW_CAPABILITY,
            "enhancement": RequestType.ENHANCEMENT,
            "compliance": RequestType.COMPLIANCE,
            "infrastructure": RequestType.INFRASTRUCTURE,
            "research": RequestType.RESEARCH,
            "other": RequestType.OTHER,
        }
        if key in mapping:
            return mapping[key], f"Request type stated as '{raw}'."

    lower = text.lower()
    if re.search(
        r"\b(compliance|regulat|audit|gdpr|sox|hipaa|policy|mandatory)\b", lower
    ):
        return RequestType.COMPLIANCE, "Compliance or regulatory language was detected."
    if re.search(
        r"\b(migrat|upgrade|cloud|infrastructure|legacy|server|network|technical debt)\b",
        lower,
    ):
        return (
            RequestType.INFRASTRUCTURE,
            "Migration or infrastructure language was detected.",
        )
    if re.search(
        r"\b(research|proof of concept|poc|prototype|experiment|feasibility|study)\b",
        lower,
    ):
        return RequestType.RESEARCH, "Research or prototype language was detected."
    if re.search(
        r"\b(enhance|improve|optimi[sz]e|automat|streamlin|redesign|extend|simplif)\b",
        lower,
    ):
        return RequestType.ENHANCEMENT, "Enhancement or improvement language was detected."
    if re.search(
        r"\b(new|build|launch|create|introduce|develop|portal|app|system|solution)\b",
        lower,
    ):
        return RequestType.NEW_CAPABILITY, "New-capability language was detected."
    return RequestType.OTHER, "No clear request type was stated."


# ---------------------------------------------------------------------------
# Financial extraction
# ---------------------------------------------------------------------------

_MAG = r"(?P<mag>million|billion|thousand|bn|k|m)"
_MONEY_RE = re.compile(
    r"(?P<cur>USD|EUR|GBP|AUD|CAD|INR|SGD|\$|€|£|₹)\s?"
    rf"(?P<amt>\d[\d,]*(?:\.\d+)?)\s?(?:{_MAG}\b)?",
    re.I,
)
_BARE_RE = re.compile(rf"(?P<amt>\d[\d,]*(?:\.\d+)?)\s?{_MAG}\b", re.I)
_CURRENCY_SYMBOLS = {"$": "USD", "€": "EUR", "£": "GBP", "₹": "INR"}


def _currency_code(raw: str | None) -> str | None:
    if not raw:
        return None
    value = raw.strip().upper()
    if value in _CURRENCY_SYMBOLS:
        return _CURRENCY_SYMBOLS[value]
    if len(value) == 3 and value.isalpha():
        return value
    return None


def _parse_amount(amount: str, magnitude: str | None) -> float:
    value = float(amount.replace(",", ""))
    mag = (magnitude or "").lower()
    if mag in {"k", "thousand"}:
        value *= 1_000
    elif mag in {"m", "million"}:
        value *= 1_000_000
    elif mag in {"bn", "billion"}:
        value *= 1_000_000_000
    return value


_CATEGORY_WORDS: dict[str, tuple[str, ...]] = {
    "benefit": ("benefit", "saving", "revenue", "return on", "roi", "avoid"),
    "capex": ("capex", "capital expenditure", "capital cost"),
    "opex": (
        "opex",
        "operating",
        "operational",
        "running",
        "run cost",
        "license",
        "subscription",
    ),
}


def _amount_category(text: str, start: int, end: int) -> str:
    """Pick the category whose keyword is nearest to the amount."""
    window_start = max(0, start - 80)
    window_end = min(len(text), end + 80)
    window = text[window_start:window_end].lower()

    best_category = "opex"
    best_distance = 10**9
    for category, words in _CATEGORY_WORDS.items():
        for word in words:
            index = window.find(word)
            if index == -1:
                continue
            distance = abs((window_start + index) - start)
            if distance < best_distance:
                best_distance = distance
                best_category = category
    return best_category


def _extract_finance(text: str, default_currency: str) -> DraftFinance:
    totals = {"capex": 0.0, "opex": 0.0, "benefit": 0.0}
    currency: str | None = None
    first_position: int | None = None
    spans: list[tuple[int, int]] = []

    for match in _MONEY_RE.finditer(text):
        spans.append((match.start(), match.end()))
        currency = currency or _currency_code(match.group("cur"))
        amount = _parse_amount(match.group("amt"), match.group("mag"))
        category = _amount_category(text, match.start(), match.end())
        totals[category] += amount
        if first_position is None:
            first_position = match.start()

    for match in _BARE_RE.finditer(text):
        if any(start <= match.start() < end for start, end in spans):
            continue
        amount = _parse_amount(match.group("amt"), match.group("mag"))
        category = _amount_category(text, match.start(), match.end())
        totals[category] += amount
        if first_position is None:
            first_position = match.start()

    has_amounts = any(value > 0 for value in totals.values())
    source = (
        _sentence_around(text, first_position) if first_position is not None else None
    )
    return DraftFinance(
        currency=currency or default_currency or "USD",
        capex=round(totals["capex"], 2),
        opex=round(totals["opex"], 2),
        benefit=round(totals["benefit"], 2) if totals["benefit"] > 0 else None,
        fiscal_period=None,
        confidence=0.8 if has_amounts else 0.1,
        source_snippet=source,
    )


# ---------------------------------------------------------------------------
# Resource extraction
# ---------------------------------------------------------------------------

_QTY = (
    r"(?P<qty>\d+(?:\.\d+)?|a\s+few|few|several|a\s+couple|couple|an?|one|two|"
    r"three|four|five|six|seven|eight|nine|ten)"
)
_ROLE = (
    r"(?P<role>software\s+engineers?|engineers?|developers?|devs?|designers?|"
    r"ux\s+designers?|ui\s+designers?|business\s+analysts?|analysts?|"
    r"project\s+managers?|pms?|delivery\s+managers?|qa\s+engineers?|testers?|"
    r"solution\s+architects?|architects?|data\s+scientists?|data\s+engineers?|"
    r"product\s+owners?|scrum\s+masters?|consultants?)"
)
_RESOURCE_RE = re.compile(
    rf"\b{_QTY}\s+(?:[a-z]+\s+){{0,2}}?{_ROLE}\b", re.I
)
_TEAM_RE = re.compile(
    r"\b(?:a\s+)?team\s+of\s+(?P<tqty>\d+(?:\.\d+)?|a\s+few|several|"
    r"a\s+couple|an?|one|two|three|four|five|six|seven|eight|nine|ten)\b",
    re.I,
)


def _quantity_range(raw: str) -> tuple[float, float]:
    value = re.sub(r"\s+", " ", raw.strip().lower())
    if value in {"a few", "few"}:
        return 2.0, 4.0
    if value == "several":
        return 3.0, 5.0
    if value in {"a couple", "couple"}:
        return 2.0, 2.0
    if value in {"a", "an", "one"}:
        return 1.0, 1.0
    if value in WORD_NUMBERS:
        number = float(WORD_NUMBERS[value])
        return number, number
    try:
        number = float(value)
        return number, number
    except ValueError:
        return 1.0, 1.0


def _canonical_role(raw: str) -> str:
    role = re.sub(r"\s+", " ", raw.strip().lower())
    if "qa" in role or "tester" in role:
        return "QA Engineer"
    if "data scientist" in role:
        return "Data Scientist"
    if "data engineer" in role:
        return "Data Engineer"
    if "software engineer" in role:
        return "Software Engineer"
    if "engineer" in role:
        return "Engineer"
    if "developer" in role or role in {"dev", "devs"}:
        return "Developer"
    if "designer" in role:
        return "Designer"
    if "business analyst" in role:
        return "Business Analyst"
    if "analyst" in role:
        return "Analyst"
    if "project manager" in role or role in {"pm", "pms"}:
        return "Project Manager"
    if "delivery manager" in role:
        return "Delivery Manager"
    if "architect" in role:
        return "Architect"
    if "product owner" in role:
        return "Product Owner"
    if "scrum master" in role:
        return "Scrum Master"
    if "consultant" in role:
        return "Consultant"
    return role.title()


def _duration_values(duration: tuple[int, int] | None) -> tuple[int, int]:
    if not duration:
        return 0, 0
    return int(duration[0]), int(duration[1])


def _extract_resources(
    text: str, global_duration: tuple[int, int] | None
) -> list[DraftResource]:
    resources: list[DraftResource] = []

    for match in _RESOURCE_RE.finditer(text):
        fte_min, fte_max = _quantity_range(match.group("qty"))
        sentence = _sentence_around(text, match.start())
        duration = _duration_after(text, match.end()) or global_duration
        duration_min, duration_max = _duration_values(duration)
        unconfirmed = duration_max <= 0 or fte_max <= 0
        resources.append(
            DraftResource(
                role=_canonical_role(match.group("role")),
                fte_min=fte_min,
                fte_max=fte_max,
                duration_weeks_min=duration_min,
                duration_weeks_max=duration_max,
                confidence=0.35 if unconfirmed else 0.8,
                unconfirmed=unconfirmed,
                source_snippet=sentence,
            )
        )

    for match in _TEAM_RE.finditer(text):
        fte_min, fte_max = _quantity_range(match.group("tqty"))
        sentence = _sentence_around(text, match.start())
        duration = _duration_after(text, match.end()) or global_duration
        duration_min, duration_max = _duration_values(duration)
        unconfirmed = duration_max <= 0
        resources.append(
            DraftResource(
                role="Cross-functional team",
                fte_min=fte_min,
                fte_max=fte_max,
                duration_weeks_min=duration_min,
                duration_weeks_max=duration_max,
                confidence=0.3 if unconfirmed else 0.7,
                unconfirmed=unconfirmed,
                source_snippet=sentence,
            )
        )

    if not resources and re.search(
        r"\b(team|developers?|engineers?|designers?|analysts?|resources?|staff|"
        r"people|headcount)\b",
        text,
        re.I,
    ):
        lower = text.lower()
        position = lower.find("resource")
        snippet = _sentence_around(text, position) if position >= 0 else text[:200]
        resources.append(
            DraftResource(
                role="Unspecified resource",
                fte_min=1.0,
                fte_max=3.0,
                duration_weeks_min=0,
                duration_weeks_max=0,
                confidence=0.2,
                unconfirmed=True,
                source_snippet=snippet,
            )
        )

    return resources


def _total_fte_weeks(resources: list[DraftResource]) -> float:
    total = 0.0
    for resource in resources:
        fte = (
            resource.fte
            if resource.fte is not None
            else ((resource.fte_min or 0) + (resource.fte_max or 0)) / 2
        )
        duration = (
            resource.duration_weeks
            if resource.duration_weeks is not None
            else (
                (resource.duration_weeks_min or 0)
                + (resource.duration_weeks_max or 0)
            )
            / 2
        )
        if duration <= 0:
            duration = 12
        total += fte * duration
    return total


# ---------------------------------------------------------------------------
# Requester extraction
# ---------------------------------------------------------------------------


def _extract_phone(text: str) -> str | None:
    match = re.search(
        r"(?im)^\s*(?:phone|tel|telephone|mobile)\s*:\s*(.+)$", text
    )
    if match:
        return match.group(1).strip()
    match = re.search(
        r"(\+\d[\d\s().-]{7,}\d|\(\d{2,4}\)[\d\s.-]{6,}\d)", text
    )
    return match.group(0).strip() if match else None


def _extract_requester(
    request: IntakeRequest, from_name: str | None
) -> Requester | None:
    base = request.requester
    text = request.raw_text
    email = (base.email if base else None) or _first(
        r"([\w.+-]+@[\w-]+\.[\w.-]+)", text
    )
    phone = (base.phone if base else None) or _extract_phone(text)
    name = (base.name if base else None) or from_name
    business_unit = base.business_unit if base else None
    if not any([name, email, phone, business_unit]):
        return None
    return Requester(
        name=name, email=email, phone=phone, business_unit=business_unit
    )


# ---------------------------------------------------------------------------
# Public entry point
# ---------------------------------------------------------------------------


def fallback_extract(request: IntakeRequest) -> DraftExtraction:
    """Extract a draft using deterministic rules only."""
    text = request.raw_text
    title, title_evidence, title_confidence = _extract_title(text)
    from_name, from_business_unit = _extract_from(text)
    sponsor, sponsor_evidence, sponsor_confidence = _extract_sponsor(text)
    business_unit, bu_evidence, bu_confidence = _extract_business_unit(
        text, from_business_unit, request
    )
    description, description_evidence, description_confidence = _extract_description(
        text
    )
    request_type, request_type_rationale = _extract_request_type(text)
    date_range = parse_date_range(text)
    finance = _extract_finance(text, request.currency)
    resources = _extract_resources(text, date_range.duration_weeks)
    objectives = match_objectives(text)
    requester = _extract_requester(request, from_name)

    ratings = heuristic_ratings(
        total_fte_weeks=_total_fte_weeks(resources),
        has_resources=bool(resources),
        objective_count=len(objectives),
        start=date_range.start,
        end=date_range.end,
        text=text,
        sponsor=sponsor,
        has_financial_value=bool(
            finance.benefit or finance.capex or finance.opex
        ),
    )

    evidence = {
        "name": title_evidence,
        "sponsor": sponsor_evidence,
        "business_unit": bu_evidence,
        "description": description_evidence,
        "requested_start_date": (
            date_range.start.isoformat() if date_range.start else ""
        ),
        "requested_end_date": date_range.end.isoformat() if date_range.end else "",
        "financial_forecast": finance.source_snippet or "",
        "resources": "; ".join(
            resource.source_snippet
            for resource in resources
            if resource.source_snippet
        ),
        "strategic_objectives": ", ".join(objective.name for objective in objectives),
        "request_type": request_type_rationale,
    }
    evidence = {key: value for key, value in evidence.items() if value}

    field_confidence = {
        "title": title_confidence,
        "sponsor": sponsor_confidence,
        "business_unit": bu_confidence,
        "description": description_confidence,
        "request_type": 0.6,
        "requested_start_date": 0.7 if date_range.start else 0.0,
        "requested_end_date": 0.7 if date_range.end else 0.0,
        "financial_forecast": finance.confidence or 0.0,
        "resources": (
            0.7
            if resources and not any(resource.unconfirmed for resource in resources)
            else (0.35 if resources else 0.0)
        ),
        "strategic_objectives": 0.7 if objectives else 0.0,
    }

    ambiguities: list[str] = []
    if not title:
        ambiguities.append("Request title was not explicit.")
    if not sponsor:
        ambiguities.append("No sponsor was named.")
    if not business_unit:
        ambiguities.append("No business unit was stated.")
    if not date_range.start:
        ambiguities.append("No requested start date was stated.")
    if not date_range.end:
        ambiguities.append("No requested end date was stated.")
    if not any([finance.capex, finance.opex, finance.benefit]):
        ambiguities.append("No financial forecast was stated.")
    if not resources:
        ambiguities.append("No resource requirements were stated.")
    elif any(resource.unconfirmed for resource in resources):
        ambiguities.append("Resource FTE or duration is unconfirmed.")
    if not objectives:
        ambiguities.append("No strategic objective could be mapped.")
    if requester is None:
        ambiguities.append("No requester contact details were found.")

    return DraftExtraction(
        title=title,
        sponsor=sponsor,
        business_unit=business_unit,
        description=description,
        request_type=request_type.value,
        requested_start_date=(
            date_range.start.isoformat() if date_range.start else None
        ),
        requested_end_date=date_range.end.isoformat() if date_range.end else None,
        requester_name=requester.name if requester else None,
        requester_email=requester.email if requester else None,
        requester_phone=requester.phone if requester else None,
        finance=finance,
        resources=resources,
        strategic_objective_ids=[objective.id for objective in objectives],
        ratings=DraftRatings(
            impact=ratings.impact.value,
            impact_rationale=ratings.impact.rationale,
            urgency=ratings.urgency.value,
            urgency_rationale=ratings.urgency.rationale,
            effort=ratings.effort.value,
            effort_rationale=ratings.effort.rationale,
        ),
        ambiguities=ambiguities,
        field_confidence=field_confidence,
        evidence=evidence,
        request_type_rationale=request_type_rationale,
    )
