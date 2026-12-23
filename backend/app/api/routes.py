"""HTTP routes for the demand-intake API."""

from __future__ import annotations

import json
from typing import Any

from fastapi import APIRouter, HTTPException

from ..config import settings
from ..contracts import clarity_demand_json_schema
from ..repositories.memory_store import store
from ..schemas.clarity import ApprovalResponse, DemandPayload
from ..schemas.intake import (
    ApprovalRequest,
    IntakeListResponse,
    IntakeRequest,
    IntakeSummary,
)
from ..services.confirmation import open_items_status
from ..services.pipeline import process_intake
from ..services.reference_data import (
    baseline_metrics,
    scoring_rubric,
    strategic_objectives_document,
)

router = APIRouter()


# ---------------------------------------------------------------------------
# Reference data and contract
# ---------------------------------------------------------------------------


@router.get(
    "/strategic-objectives",
    tags=["reference data"],
    summary="List the organisation's strategic objectives",
    description=(
        "Returns the strategic objectives used to map each request, with the "
        "confirmation status from app/data/strategic_objectives.json. The "
        "default list is a placeholder until the business sets status to "
        "'confirmed'."
    ),
)
def get_strategic_objectives() -> dict[str, Any]:
    return strategic_objectives_document()


@router.get(
    "/schema/clarity-demand",
    tags=["contract"],
    summary="Return the active CA Clarity demand JSON Schema",
    description=(
        "By default this is the confirmed v1 Clarity demand schema. Set "
        "CLARITY_SCHEMA_SOURCE=mock for the generated development mock, or "
        "point CLARITY_SCHEMA_PATH at a newer confirmed schema."
    ),
)
def get_clarity_demand_schema() -> dict[str, Any]:
    try:
        return clarity_demand_json_schema()
    except (FileNotFoundError, ValueError, json.JSONDecodeError) as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Clarity schema configuration is invalid: {exc}",
        ) from exc


@router.get(
    "/meta/scoring-rubric",
    tags=["contract"],
    summary="Return the priority-scoring rubric and tier rules",
    description=(
        "Documents the score formula, the 1-5 rating definitions, the high/low "
        "bands, the tier rules, the mid-range tier policy and the P1 policy."
    ),
)
def get_scoring_rubric() -> dict[str, Any]:
    return scoring_rubric()


@router.get(
    "/meta/baseline-metrics",
    tags=["reference data"],
    summary="Return the success-metric baselines and pilot plan",
    description=(
        "Returns the PRD success metrics, their baseline status and the planned "
        "pilot sample sizes. Baselines are placeholders until measured at pilot "
        "start."
    ),
)
def get_baseline_metrics() -> dict[str, Any]:
    return baseline_metrics()


@router.get(
    "/meta/open-items",
    tags=["reference data"],
    summary="Report confirmation status of the open PRD items",
    description=(
        "Shows whether each open PRD item is still a placeholder/mock or has "
        "been marked confirmed in configuration or reference data."
    ),
)
def get_open_items() -> dict[str, Any]:
    return open_items_status()


# ---------------------------------------------------------------------------
# Intake pipeline
# ---------------------------------------------------------------------------


@router.post(
    "/intake/parse",
    response_model=DemandPayload,
    tags=["intake"],
    summary="Parse a natural-language request into a Clarity-ready payload",
    description=(
        "Runs the full pipeline: extraction (Gemini with a deterministic "
        "fallback), completeness validation and PMO brief, financial and "
        "resource normalisation, scoring and tiering, and payload generation. "
        "The payload is held at the PMO review gate; nothing is submitted to "
        "Clarity."
    ),
)
async def parse_intake(request: IntakeRequest) -> DemandPayload:
    demand_id = store.next_id()
    payload = await process_intake(request, demand_id)
    return store.save(payload)


@router.get(
    "/intake",
    response_model=IntakeListResponse,
    tags=["intake"],
    summary="List generated demand payloads (newest first)",
)
def list_intake() -> IntakeListResponse:
    return IntakeListResponse(
        items=[
            IntakeSummary(
                demand_id=payload.meta.demand_id,
                name=payload.clarity_demand.name,
                tier=payload.clarity_demand.triage.tier,
                priority_score=payload.clarity_demand.priority_score,
                status=payload.review.status,
                created_at=payload.meta.created_at,
                extraction_source=payload.meta.extraction_source,
            )
            for payload in store.list()
        ]
    )


@router.get(
    "/intake/{demand_id}",
    response_model=DemandPayload,
    tags=["intake"],
    summary="Retrieve a generated demand payload",
)
def get_intake(demand_id: str) -> DemandPayload:
    payload = store.get(demand_id)
    if payload is None:
        raise HTTPException(
            status_code=404, detail=f"Demand '{demand_id}' was not found."
        )
    return payload


@router.post(
    "/intake/{demand_id}/approve",
    response_model=ApprovalResponse,
    tags=["review"],
    summary="PMO approval gate (mock; nothing is submitted)",
    description=(
        "Records the PMO analyst's approval and optional tier override in the "
        "audit log. This is a mock gate: no Clarity submission is attempted."
    ),
)
def approve_intake(demand_id: str, body: ApprovalRequest) -> ApprovalResponse:
    payload = store.get(demand_id)
    if payload is None:
        raise HTTPException(
            status_code=404, detail=f"Demand '{demand_id}' was not found."
        )
    updated = store.approve(
        demand_id,
        approved_by=body.approved_by,
        confirmed_tier=body.confirmed_tier,
        notes=body.notes,
        confirmed_values=body.confirmed_values,
    )
    return ApprovalResponse(demand_id=demand_id, review=updated.review)
