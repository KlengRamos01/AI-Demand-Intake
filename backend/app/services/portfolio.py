"""Batch portfolio ranking for P1 selection."""

from __future__ import annotations

from datetime import datetime, timezone

from ..repositories.memory_store import store
from ..schemas.clarity import DemandPayload
from ..schemas.common import AuditEntry
from ..schemas.intake import PortfolioRankedItem, PortfolioRankResponse
from .reference_data import p1_policy
from .scorer import decide_tier

DEFAULT_TIE_BREAKS = [
    "priority_score desc",
    "effort asc",
    "impact desc",
    "urgency desc",
    "created_at asc",
    "demand_id asc",
]


class PortfolioDemandNotFound(KeyError):
    """A requested demand ID is not in the in-memory store."""


def _rank_key(payload: DemandPayload) -> tuple:
    demand = payload.clarity_demand
    return (
        -demand.priority_score,
        demand.ratings.effort.value,
        -demand.ratings.impact.value,
        -demand.ratings.urgency.value,
        payload.meta.created_at,
        payload.meta.demand_id,
    )


def rank_portfolio(
    *,
    demand_ids: list[str] | None = None,
    top_fraction: float | None = None,
) -> PortfolioRankResponse:
    """Rank stored demands and apply the P1 top-fraction rule.

    Ties are broken deterministically by priority score, lower effort, higher
    impact, higher urgency, earlier creation time and finally demand ID.
    """
    policy = p1_policy()
    fraction = (
        float(top_fraction)
        if top_fraction is not None
        else float(policy.get("portfolio_rank_top_fraction", 0.15))
    )
    tie_breaks = list(policy.get("tie_break_order") or DEFAULT_TIE_BREAKS)

    if demand_ids is None:
        payloads = store.list()
    else:
        payloads = []
        for demand_id in demand_ids:
            payload = store.get(demand_id)
            if payload is None:
                raise PortfolioDemandNotFound(demand_id)
            payloads.append(payload)

    if not payloads:
        raise ValueError("No demands are available to rank.")

    ordered = sorted(payloads, key=_rank_key)
    size = len(ordered)
    top_count = sum(
        1 for rank in range(1, size + 1) if rank / size <= fraction
    )
    now = datetime.now(timezone.utc)
    items: list[PortfolioRankedItem] = []

    for rank, stored in enumerate(ordered, start=1):
        payload = stored.model_copy(deep=True)
        demand = payload.clarity_demand
        triage = decide_tier(
            demand.ratings.impact.value,
            demand.ratings.urgency.value,
            demand.ratings.effort.value,
            demand.priority_score,
            portfolio_rank=rank,
            portfolio_size=size,
            portfolio_top_fraction=fraction,
        )
        demand.triage = triage
        percentile = round(rank / size * 100, 2)
        demand.audit_log.append(
            AuditEntry(
                timestamp=now,
                actor="system",
                action="portfolio_ranked",
                notes=(
                    f"Ranked {rank} of {size} ({percentile:g}th percentile); "
                    f"tier {triage.tier.value} via {triage.basis}."
                ),
            )
        )
        store.save(payload)
        items.append(
            PortfolioRankedItem(
                rank=rank,
                demand_id=payload.meta.demand_id,
                name=demand.name,
                priority_score=demand.priority_score,
                tier=triage.tier,
                basis=triage.basis,
                portfolio_size=size,
                portfolio_percentile=percentile,
            )
        )

    return PortfolioRankResponse(
        portfolio_size=size,
        top_fraction=fraction,
        top_count=top_count,
        tie_break_order=tie_breaks,
        items=items,
    )
