"""Priority scoring, tier selection and heuristic ratings."""

from __future__ import annotations

import re
from datetime import date

from ..schemas.clarity import Ratings, Triage
from ..schemas.common import (
    TIER_ACTIONS,
    TIER_LABELS,
    Rating,
    Tier,
)

RISK_WORDS = (
    "urgent", "asap", "critical", "deadline", "penalty", "regulatory",
    "risk", "must", "compliance", "breach", "escalat",
)
VALUE_WORDS = (
    "revenue", "saving", "benefit", "efficiency", "customer", "compliance",
    "productiv", "reduce cost", "roi", "growth", "risk reduction",
)
LOW_VALUE_WORDS = (
    "nice to have", "nice-to-have", "low priority", "minor", "optional",
    "not urgent", "when possible",
)
EXEC_WORDS = ("ceo", "cfo", "coo", "cio", "board", "executive", "chief")


def clamp_rating(value: float) -> float:
    """Clamp to 1-5 and round to the nearest 0.5."""
    return round(min(5.0, max(1.0, value)) * 2) / 2


def compute_score(impact: float, urgency: float, effort: float) -> float:
    """Compute ``(impact + urgency) / effort``, bounded to 0.4-10.0."""
    effort = max(1.0, effort)
    score = (impact + urgency) / effort
    return round(min(10.0, max(0.4, score)), 2)


def decide_tier(
    impact: float, urgency: float, effort: float, score: float
) -> Triage:
    """Apply the process-map rules, then the provisional mid-range rules."""
    high = lambda value: value >= 4.5  # noqa: E731
    low = lambda value: value < 2.0  # noqa: E731

    tier: Tier
    basis: str
    portfolio_rank_required = False

    if low(impact) and high(effort):
        tier, basis = Tier.DROP, "rule"
    elif high(impact) and high(urgency) and not high(effort):
        tier, basis = Tier.P1, "single_request_proxy"
        portfolio_rank_required = True
    elif high(impact) and low(effort):
        tier, basis = Tier.P2, "rule"
    elif high(impact) and high(effort):
        tier, basis = Tier.P3, "rule"
    elif low(impact) and low(urgency):
        tier, basis = Tier.P4, "rule"
    elif score >= 3.0 and effort < 4.5:
        tier, basis = Tier.P2, "provisional_score_band"
    elif score >= 3.0:
        tier, basis = Tier.P3, "provisional_score_band"
    elif score >= 1.5:
        tier, basis = Tier.P4, "provisional_score_band"
    else:
        tier, basis = Tier.DROP, "provisional_score_band"

    rationale = (
        f"impact {impact:g} (high={high(impact)}), "
        f"urgency {urgency:g} (high={high(urgency)}), "
        f"effort {effort:g} (low={low(effort)}, high={high(effort)}), "
        f"score {score:g}; tier {tier.value} via {basis}."
    )
    if basis == "single_request_proxy":
        rationale += (
            " P1 normally requires portfolio ranking; this is a single-request "
            "proxy and the analyst must confirm the tier."
        )
    elif basis == "provisional_score_band":
        rationale += (
            " A mid-range rating combination has no confirmed rule yet; this "
            "mapping is provisional and requires analyst confirmation."
        )

    return Triage(
        tier=tier,
        tier_label=TIER_LABELS[tier],
        required_action=TIER_ACTIONS[tier],
        basis=basis,
        analyst_confirmation_required=True,
        portfolio_rank_required=portfolio_rank_required,
        rationale=rationale,
    )


def heuristic_ratings(
    *,
    total_fte_weeks: float | None,
    has_resources: bool,
    objective_count: int,
    start: date | None,
    end: date | None,
    text: str,
    sponsor: str | None,
    has_financial_value: bool,
) -> Ratings:
    """Deterministic ratings used when the model omits or fumbles a rating."""
    lower = text.lower()

    # Effort
    if not has_resources:
        effort_value = 3.0
        effort_reason = (
            "No resource requirements were stated; effort is provisionally "
            "mid-range pending clarification."
        )
    elif not total_fte_weeks or total_fte_weeks <= 0:
        effort_value = 3.0
        effort_reason = (
            "Resource duration is unconfirmed; effort is provisionally mid-range."
        )
    elif total_fte_weeks <= 4:
        effort_value = 1.0
        effort_reason = f"About {total_fte_weeks:g} FTE-weeks of work."
    elif total_fte_weeks <= 12:
        effort_value = 2.0
        effort_reason = f"About {total_fte_weeks:g} FTE-weeks of work."
    elif total_fte_weeks <= 26:
        effort_value = 3.0
        effort_reason = f"About {total_fte_weeks:g} FTE-weeks of work."
    elif total_fte_weeks <= 52:
        effort_value = 4.0
        effort_reason = f"About {total_fte_weeks:g} FTE-weeks of work."
    else:
        effort_value = 5.0
        effort_reason = f"More than a year of effort ({total_fte_weeks:g} FTE-weeks)."

    # Urgency
    urgency_value = 2.0
    urgency_reason = "No target date was supplied."
    if end is not None:
        days = (end - date.today()).days
        if days <= 60:
            urgency_value = 5.0
        elif days <= 120:
            urgency_value = 4.0
        elif days <= 240:
            urgency_value = 3.0
        elif days <= 365:
            urgency_value = 2.5
        else:
            urgency_value = 2.0
        urgency_reason = f"Target completion {end.isoformat()} ({days} days away)."
    elif start is not None:
        urgency_value = 3.0
        urgency_reason = f"Requested start {start.isoformat()}; no completion date."
    if any(word in lower for word in RISK_WORDS):
        urgency_value += 1.0
        urgency_reason += " The request states a risk, deadline or compliance driver."

    # Impact
    impact_value = 2.0
    impact_reasons: list[str] = []
    if objective_count:
        impact_value += 1.0
        impact_reasons.append(
            f"supports {objective_count} strategic objective(s)"
        )
    if has_financial_value:
        impact_value += 1.0
        impact_reasons.append("has a stated financial value or benefit")
    if any(word in lower for word in VALUE_WORDS):
        impact_value += 0.5
        impact_reasons.append("uses clear business-value language")
    if sponsor:
        impact_value += 0.5
        impact_reasons.append("has a named sponsor")
    if any(word in lower for word in EXEC_WORDS):
        impact_value += 0.5
        impact_reasons.append("is sponsored at executive level")
    if any(word in lower for word in LOW_VALUE_WORDS):
        impact_value -= 1.0
        impact_reasons.append("is described as low priority or optional")
    impact_reason = (
        "Impact reflects strategic alignment and financial value: "
        + ("; ".join(impact_reasons) if impact_reasons else "limited evidence supplied")
        + "."
    )

    return Ratings(
        impact=Rating(value=clamp_rating(impact_value), rationale=impact_reason),
        urgency=Rating(value=clamp_rating(urgency_value), rationale=urgency_reason),
        effort=Rating(value=clamp_rating(effort_value), rationale=effort_reason),
    )
