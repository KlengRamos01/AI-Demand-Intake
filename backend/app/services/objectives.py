"""Map free text to the organisation's strategic objectives."""

from __future__ import annotations

import re

from ..schemas.clarity import StrategicObjectiveMatch
from .reference_data import strategic_objectives

# Extra vocabulary per objective to catch wording that does not share tokens
# with the objective name/description.
SYNONYMS: dict[str, tuple[str, ...]] = {
    "SO-01": (
        "efficien",
        "automat",
        "streamlin",
        "manual",
        "cycle time",
        "productiv",
        "back office",
        "cost reduction",
    ),
    "SO-02": (
        "customer",
        "client",
        "contact centre",
        "contact center",
        "experience",
        "employee",
        "self-service",
        "satisfaction",
        "nps",
    ),
    "SO-03": (
        "data",
        "analytic",
        "reporting",
        "dashboard",
        "insight",
        "warehouse",
        "metric",
        "bi ",
    ),
    "SO-04": (
        "compliance",
        "regulatory",
        "regulation",
        "audit",
        "risk",
        "security",
        "privacy",
        "gdpr",
        "sox",
        "hipaa",
        "policy",
    ),
    "SO-05": (
        "revenue",
        "growth",
        "sales",
        "market share",
        "margin",
        "monetis",
        "monetiz",
        "acquisition",
    ),
    "SO-06": (
        "modernis",
        "moderniz",
        "migration",
        "migrate",
        "cloud",
        "legacy",
        "technical debt",
        "upgrade",
        "infrastructure",
        "platform",
    ),
    "SO-07": (
        "talent",
        "training",
        "hiring",
        "capability",
        "skills",
        "engagement",
        "retention",
        "learning",
    ),
    "SO-08": (
        "sustainab",
        "esg",
        "carbon",
        "emission",
        "energy",
        "environment",
        "governance",
        "social",
    ),
}

_STOPWORDS = {
    "with",
    "that",
    "this",
    "from",
    "across",
    "improve",
    "reduce",
    "create",
    "make",
    "more",
    "less",
    "business",
    "organisation",
    "organization",
    "processes",
    "systems",
    "needed",
    "deliver",
    "value",
    "outcomes",
    "build",
    "develop",
    "attract",
    "retain",
    "strategy",
    "interactions",
    "simpler",
    "faster",
}


def _keywords(objective: dict) -> set[str]:
    text = f"{objective['name']} {objective['description']}".lower()
    return {
        token
        for token in re.findall(r"[a-z]{4,}", text)
        if token not in _STOPWORDS
    }


def match_objectives(text: str, limit: int = 3) -> list[StrategicObjectiveMatch]:
    """Return the best keyword matches between ``text`` and the objectives."""
    lower = text.lower()
    scored: list[tuple[float, dict]] = []
    for objective in strategic_objectives():
        hits = sum(1 for keyword in _keywords(objective) if keyword in lower)
        extra = sum(
            1 for keyword in SYNONYMS.get(objective["id"], ()) if keyword in lower
        )
        score = hits + 1.5 * extra
        if score > 0:
            scored.append((score, objective))

    scored.sort(key=lambda pair: (-pair[0], pair[1]["id"]))
    matches: list[StrategicObjectiveMatch] = []
    for score, objective in scored[:limit]:
        matches.append(
            StrategicObjectiveMatch(
                id=objective["id"],
                name=objective["name"],
                confidence=round(min(1.0, 0.45 + 0.15 * score), 2),
                rationale=f"Keyword overlap score {score:.1f}.",
            )
        )
    return matches
