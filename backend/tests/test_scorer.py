"""Scoring formula and tier-rule tests."""

from __future__ import annotations

import pytest

from app.schemas.common import Tier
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
        (5.0, 5.0, 3.0, Tier.P1, "single_request_proxy"),
        (5.0, 3.0, 1.0, Tier.P2, "rule"),
        (5.0, 3.0, 4.5, Tier.P3, "rule"),
        (1.0, 1.0, 3.0, Tier.P4, "rule"),
        (3.0, 4.0, 2.0, Tier.P2, "provisional_score_band"),
        (4.0, 4.0, 4.0, Tier.P4, "provisional_score_band"),
        (2.0, 2.0, 4.0, Tier.DROP, "provisional_score_band"),
        (4.4, 4.4, 2.0, Tier.P2, "provisional_score_band"),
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


def test_p1_is_flagged_as_portfolio_proxy() -> None:
    score = compute_score(5.0, 5.0, 3.0)
    triage = decide_tier(5.0, 5.0, 3.0, score)
    assert triage.tier == Tier.P1
    assert triage.portfolio_rank_required is True
    assert triage.analyst_confirmation_required is True


def test_provisional_midrange_is_flagged() -> None:
    score = compute_score(3.0, 4.0, 2.0)
    triage = decide_tier(3.0, 4.0, 2.0, score)
    assert triage.basis == "provisional_score_band"
    assert triage.analyst_confirmation_required is True
