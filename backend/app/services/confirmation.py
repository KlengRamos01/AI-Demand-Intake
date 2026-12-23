"""Status of the business confirmation items carried from the PRD.

Nothing here invents a business decision. Each item reports whether the
configured reference data or schema has been marked confirmed, so the team can
see what is still a placeholder before a real Clarity integration.
"""

from __future__ import annotations

from typing import Any

from ..config import settings
from .reference_data import (
    baseline_metrics,
    scoring_rubric,
    strategic_objectives_document,
)


def _item(
    *,
    item_id: str,
    label: str,
    status: str,
    configuration: str,
    details: dict[str, Any] | None = None,
) -> dict[str, Any]:
    return {
        "id": item_id,
        "label": label,
        "status": status,
        "resolved": status == "confirmed",
        "configuration": configuration,
        "details": details or {},
    }


def open_items_status() -> dict[str, Any]:
    """Return a machine-readable status for each open PRD confirmation item."""
    if settings.clarity_schema_source == "clarity":
        schema_status = (
            "confirmed"
            if settings.clarity_schema_path is not None
            else "misconfigured"
        )
    else:
        schema_status = "mock"

    objectives_doc = strategic_objectives_document()
    rubric = scoring_rubric()
    baseline_doc = baseline_metrics()

    rating_definitions = rubric.get("rating_definitions", {})
    midrange = rubric.get("midrange_policy", {})
    p1 = rubric.get("p1_policy", {})

    items = [
        _item(
            item_id="clarity_schema",
            label="CA Clarity version and demand object schema",
            status=schema_status,
            configuration=(
                "Confirmed v1 schema at app/data/clarity_demand_schema.confirmed.json; "
                "set CLARITY_SCHEMA_SOURCE=mock for the generated development mock."
            ),
            details={
                "schema_source": settings.clarity_schema_source,
                "schema_path": (
                    str(settings.clarity_schema_path)
                    if settings.clarity_schema_path is not None
                    else None
                ),
            },
        ),
        _item(
            item_id="strategic_objectives",
            label="Organisation strategic objectives list",
            status=objectives_doc.get("status", "placeholder"),
            configuration=(
                "Confirmed for v1 in app/data/strategic_objectives.json; edit "
                "the list and set status to 'confirmed' when it changes."
            ),
            details={"objective_count": len(objectives_doc.get("objectives", []))},
        ),
        _item(
            item_id="rating_definitions",
            label="Definition of each 1-5 rating",
            status=rating_definitions.get("status", "placeholder"),
            configuration=(
                "Confirmed for v1 in rating_definitions in "
                "app/data/scoring_rubric.json."
            ),
        ),
        _item(
            item_id="midrange_tiers",
            label="Tier rule for mid-range ratings",
            status=midrange.get("status", "provisional"),
            configuration=(
                "Confirmed for v1 in midrange_policy.rules in "
                "app/data/scoring_rubric.json."
            ),
            details={"rule_count": len(midrange.get("rules", []))},
        ),
        _item(
            item_id="p1_portfolio_ranking",
            label="P1 rule (portfolio ranking / single-request proxy)",
            status=p1.get("status", "single_request_proxy"),
            configuration=(
                "Confirmed score rule in app/data/scoring_rubric.json; supply "
                "portfolio_rank and portfolio_size to apply the portfolio rank rule."
            ),
        ),
        _item(
            item_id="baseline_metrics",
            label="Baseline intake metrics and pilot measurements",
            status=baseline_doc.get("status", "placeholder"),
            configuration=(
                "Confirmed measurement plan in app/data/baseline_metrics.json; "
                "numeric baselines are recorded at pilot start."
            ),
            details={"pilot_status": baseline_doc.get("pilot", {}).get("status")},
        ),
    ]

    resolved = sum(1 for item in items if item["resolved"])
    return {
        "ready": resolved == len(items),
        "resolved_count": resolved,
        "total_count": len(items),
        "items": items,
    }
