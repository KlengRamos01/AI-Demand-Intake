"""Scoring formula and tier-rule tests."""

from __future__ import annotations

import pytest

from app.schemas.common import Tier
from app.services import scorer
from app.services.scorer import compute_score, decide_tier


@pytest.mark.parametrize(
    ("impact", "urgency", "effort", "expected"),
    [
        (4, 3, 3, 2.33),
        (5, 5, 1, 10.0),
        (1, 1, 5, 0.4),
        (4.5, 4.5, 4.5, 2.0),
    ],
)
def test_compute_score(impact, urgency, effort, expected) -> None:
    assert compute_score(impact, urgency, effort) == expected


@pytest.mark.parametrize(
    ("impact", "urgency", "effort", "tier", "basis"),
    [
        (1.0, 3.0, 4.5, Tier.DROP, "rule"),
        (5.0, 5.0, 3.0, Tier.P1, "rule"),
        (5.0, 3.0, 1.0, Tier.P2, "rule"),
        (5.0, 3.0, 4.5, Tier.P3, "rule"),
        (1.0, 1.0, 3.0, Tier.P4, "rule"),
        (3.0, 4.0, 2.0, Tier.P2, "rule"),
        (4.0, 4.0, 4.0, Tier.DEFER, "rule"),
        (4.0, 4.0, 3.5, Tier.P4, "rule"),
        (3.0, 4.0, 3.5, Tier.DEFER, "rule"),
        (2.0, 2.0, 4.0, Tier.DROP, "rule"),
        (4.4, 4.4, 2.0, Tier.P2, "rule"),
    ],
)
def test_decide_tier(impact, urgency, effort, tier, basis) -> None:
    score = compute_score(impact, urgency, effort)
    triage = decide_tier(impact, urgency, effort, score)
    assert triage.tier == tier
    assert triage.basis == basis
    assert triage.tier_label
    assert triage.required_action
    assert triage.rationale


def test_p1_uses_confirmed_rule_by_default() -> None:
    score = compute_score(5.0, 5.0, 3.0)
    triage = decide_tier(5.0, 5.0, 3.0, score)
    assert triage.tier == Tier.P1
    assert triage.basis == "rule"
    assert triage.portfolio_rank_required is False
    assert triage.analyst_confirmation_required is True


def test_p1_proxy_flag_when_policy_is_proxy(monkeypatch) -> None:
    monkeypatch.setattr(
        scorer,
        "p1_policy",
        lambda: {
            "status": "single_request_proxy",
            "score_rule": {
                "min_impact": 4.5,
                "min_urgency": 4.5,
                "max_effort_exclusive": 4.5,
            },
        },
    )
    score = compute_score(5.0, 5.0, 3.0)
    triage = decide_tier(5.0, 5.0, 3.0, score)
    assert triage.tier == Tier.P1
    assert triage.basis == "single_request_proxy"
    assert triage.portfolio_rank_required is True
    assert triage.analyst_confirmation_required is True


def test_provisional_midrange_is_flagged_when_configured(monkeypatch) -> None:
    monkeypatch.setattr(
        scorer,
        "midrange_policy",
        lambda: {
            "status": "provisional",
            "rules": [
                {"min_score": 1.5, "tier": "DEFER"},
                {"max_score_exclusive": 1.5, "tier": "DROP"},
            ],
        },
    )
    score = compute_score(3.0, 4.0, 2.0)
    triage = decide_tier(3.0, 4.0, 2.0, score)
    assert triage.basis == "provisional_score_band"
    assert triage.analyst_confirmation_required is True
