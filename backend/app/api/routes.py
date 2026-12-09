"""HTTP routes for the demand-intake API."""

from __future__ import annotations

import json
from functools import lru_cache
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
from ..services.pipeline import process_intake

router = APIRouter()


@lru_cache(maxsize=8)
def _load_data(filename: str) -> dict[str, Any]:
    path = settings.data_dir / filename
    if not path.exists():
        raise HTTPException(
            status_code=500, detail=f"Reference data file '{filename}' is missing."
        )
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:  # pragma: no cover - defensive
        raise HTTPException(
            status_code=500, detail=f"Reference data file '{filename}' is invalid JSON."
        ) from exc


# ---------------------------------------------------------------------------
# Reference data and contract
# ---------------------------------------------------------------------------


@router.get(
    "/strategic-objectives",
    tags=["reference data"],
    summary="List the organisation's strategic objectives",
    description=(
        "Returns the strategic objectives used to map each request. The list is a "
        "mock pending confirmation of the organisation's current objectives (PRD "
        "open item)."
    ),
)
def get_strategic_objectives() -> dict[str, Any]:
    return _load_data("strategic_objectives.json")


@router.get(
    "/schema/clarity-demand",
    tags=["contract"],
    summary="Return the mock CA Clarity demand JSON Schema",
    description=(
        "The schema is generated from the canonical Pydantic model so the "
        "contract cannot drift. It is labelled as a mock until the Clarity "
        "version and demand object are confirmed."
    ),
)
def get_clarity_demand_schema() -> dict[str, Any]:
    return clarity_demand_json_schema()


@router.get(
    "/meta/scoring-rubric",
    tags=["contract"],
    summary="Return the priority-scoring rubric and tier rules",
    description=(
        "Documents the score formula, the 1-5 rating scales, the high/low bands, "
        "the tier rules and the provisional mid-range mapping."
    ),
)
def get_scoring_rubric() -> dict[str, Any]:
    return _load_data("scoring_rubric.json")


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
