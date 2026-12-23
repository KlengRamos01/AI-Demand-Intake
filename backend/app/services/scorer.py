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
from .reference_data import midrange_policy, p1_policy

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


DEFAULT_MIDRANGE_RULES: tuple[dict, ...] = (
    {"min_score": 3.0, "max_effort_exclusive": 4.5, "tier": "P2"},
    {"min_score": 3.0, "tier": "P3"},
    {"min_score": 2.25, "max_score_exclusive": 3.0, "tier": "P4"},
    {"min_score": 1.5, "max_score_exclusive": 2.25, "tier": "DEFER"},
    {"max_score_exclusive": 1.5, "tier": "DROP"},
)
DEFAULT_P1_RULE = {
    "min_impact": 4.5,
    "min_urgency": 4.5,
    "max_effort_exclusive": 4.5,
}


def _matches_rule(
    rule: dict,
    *,
    score: float,
    impact: float,
    urgency: float,
    effort: float,
) -> bool:
    """Evaluate one structured rule from the scoring rubric."""
    checks = (
        ("min_score", lambda v: score >= v),
        ("max_score", lambda v: score <= v),
        ("max_score_exclusive", lambda v: score < v),
        ("min_impact", lambda v: impact >= v),
        ("max_impact_exclusive", lambda v: impact < v),
        ("min_urgency", lambda v: urgency >= v),
        ("max_urgency_exclusive", lambda v: urgency < v),
        ("min_effort", lambda v: effort >= v),
        ("max_effort_exclusive", lambda v: effort < v),
    )
    return all(
        comparator(float(rule[key]))
        for key, comparator in checks
        if key in rule
    )


def decide_tier(
    impact: float,
    urgency: float,
    effort: float,
    score: float,
    *,
    portfolio_rank: int | None = None,
    portfolio_size: int | None = None,
    portfolio_top_fraction: float | None = None,
) -> Triage:
    """Apply the process-map rules, then the rubric-driven policies.

    High = 4.5-5, low = 1 to <2. Mid-range combinations use ``midrange_policy``
    from ``scoring_rubric.json``. P1 uses a supplied portfolio ranking when
    available, otherwise ``p1_policy`` decides between the single-request
    proxy and a confirmed score rule.
    """
    high = lambda value: value >= 4.5  # noqa: E731
    low = lambda value: value < 2.0  # noqa: E731

    tier: Tier
    basis: str
    portfolio_rank_required = False
    portfolio_percentile: float | None = None
    applied_portfolio_rank: int | None = None
    applied_portfolio_size: int | None = None
    policy = p1_policy()
    p1_rule = {**DEFAULT_P1_RULE, **(policy.get("score_rule") or {})}
    p1_status = policy.get("status", "single_request_proxy")
    p1_matches = _matches_rule(
        p1_rule, score=score, impact=impact, urgency=urgency, effort=effort
    )

    rank_available = portfolio_rank is not None and portfolio_size is not None
    rank_is_top = False
    if rank_available:
        assert portfolio_rank is not None and portfolio_size is not None
        top_fraction = float(
            portfolio_top_fraction
            if portfolio_top_fraction is not None
            else policy.get("portfolio_rank_top_fraction", 0.15)
        )
        portfolio_percentile = round(portfolio_rank / portfolio_size * 100, 2)
        rank_is_top = portfolio_rank / portfolio_size <= top_fraction
        applied_portfolio_rank = portfolio_rank
        applied_portfolio_size = portfolio_size

    if low(impact) and high(effort):
        tier, basis = Tier.DROP, "rule"
    elif rank_available:
        # A supplied portfolio ranking overrides the single-request P1 proxy.
        if rank_is_top:
            tier, basis = Tier.P1, "rule"
        else:
            tier, basis = _tier_without_p1(
                impact, urgency, effort, score, high=high, low=low
            )
    elif p1_matches:
        if p1_status == "confirmed":
            tier, basis = Tier.P1, "rule"
        else:
            tier, basis = Tier.P1, "single_request_proxy"
            portfolio_rank_required = True
    else:
        tier, basis = _tier_without_p1(
            impact, urgency, effort, score, high=high, low=low
        )

    rationale = (
        f"impact {impact:g} (high={high(impact)}), "
        f"urgency {urgency:g} (high={high(urgency)}), "
        f"effort {effort:g} (low={low(effort)}, high={high(effort)}), "
        f"score {score:g}; tier {tier.value} via {basis}."
    )
    if rank_available:
        rationale += (
            f" Portfolio rank {applied_portfolio_rank} of "
            f"{applied_portfolio_size} ({portfolio_percentile:g}th percentile)."
        )
        if tier == Tier.P1:
            rationale += " P1 applied via the supplied portfolio rank."
    elif basis == "single_request_proxy":
        rationale += (
            " P1 normally requires portfolio ranking; this is a single-request "
            "proxy and the analyst must confirm the tier."
        )
    elif tier == Tier.P1:
        rationale += " P1 applied via the confirmed score rule."
    elif basis == "provisional_score_band":
        rationale += (
            " A mid-range rating combination has no confirmed rule yet; this "
            "mapping is provisional and requires analyst confirmation."
        )
    elif basis == "rule" and not (
        (low(impact) and high(effort))
        or (high(impact) and low(effort))
        or (high(impact) and high(effort))
        or (low(impact) and low(urgency))
        or tier == Tier.P1
    ):
        rationale += " Mid-range mapping confirmed in the scoring rubric."

    return Triage(
        tier=tier,
        tier_label=TIER_LABELS[tier],
        required_action=TIER_ACTIONS[tier],
        basis=basis,
        analyst_confirmation_required=True,
        portfolio_rank_required=portfolio_rank_required,
        portfolio_rank=applied_portfolio_rank,
        portfolio_size=applied_portfolio_size,
        portfolio_percentile=portfolio_percentile,
        rationale=rationale,
    )


def _tier_without_p1(
    impact: float,
    urgency: float,
    effort: float,
    score: float,
    *,
    high,
    low,
) -> tuple[Tier, str]:
    """Apply the non-P1 process-map rows, then the mid-range policy."""
    if high(impact) and low(effort):
        return Tier.P2, "rule"
    if high(impact) and high(effort):
        return Tier.P3, "rule"
    if low(impact) and low(urgency):
        return Tier.P4, "rule"

    policy = midrange_policy()
    rules = policy.get("rules") or list(DEFAULT_MIDRANGE_RULES)
    status = policy.get("status", "provisional")
    for rule in rules:
        if _matches_rule(
            rule, score=score, impact=impact, urgency=urgency, effort=effort
        ):
            basis = "rule" if status == "confirmed" else "provisional_score_band"
            return Tier(str(rule["tier"])), basis
    return Tier.DROP, (
        "rule" if status == "confirmed" else "provisional_score_band"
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
