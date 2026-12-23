"""Aggregate calibration report for PMO tier decisions and overrides."""

from __future__ import annotations

from collections import Counter
from typing import Any

from ..schemas.clarity import DemandPayload
from ..schemas.common import ReviewStatus


def build_calibration_report(payloads: list[DemandPayload]) -> dict[str, Any]:
    """Summarise reviewed tiers, overrides, reasons and disagreements."""
    decisions = [
        payload.clarity_demand.tier_decision
        for payload in payloads
        if payload.clarity_demand.tier_decision is not None
    ]
    overrides = [decision for decision in decisions if decision.overridden]
    reviewed = len(decisions)

    reason_counts = Counter(
        decision.override_reason_code.value
        for decision in overrides
        if decision.override_reason_code is not None
    )
    disagreement_counts = Counter(
        (decision.recommended_tier.value, decision.confirmed_tier.value)
        for decision in overrides
    )

    return {
        "reviewed_count": reviewed,
        "approved_count": sum(
            1
            for payload in payloads
            if payload.review.status == ReviewStatus.APPROVED
        ),
        "pending_count": sum(
            1
            for payload in payloads
            if payload.review.status != ReviewStatus.APPROVED
        ),
        "override_count": len(overrides),
        "match_rate": (
            round((reviewed - len(overrides)) / reviewed, 4)
            if reviewed
            else None
        ),
        "ratings_corrected_overrides": sum(
            1 for decision in overrides if decision.ratings_corrected
        ),
        "waiver_count": sum(
            1 for payload in payloads if payload.review.waiver_applied
        ),
        "by_reason_code": dict(sorted(reason_counts.items())),
        "disagreements": [
            {
                "recommended_tier": recommended,
                "confirmed_tier": confirmed,
                "count": count,
            }
            for (recommended, confirmed), count in sorted(
                disagreement_counts.items(),
                key=lambda item: (-item[1], item[0]),
            )
        ],
    }
