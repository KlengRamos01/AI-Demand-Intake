"""End-to-end intake pipeline."""

from __future__ import annotations

from time import perf_counter

from ..schemas.clarity import DemandPayload
from ..schemas.intake import IntakeRequest
from .completeness import assess_completeness
from .extractor import extract
from .normalize import normalize
from .payload_builder import build_payload
from .scorer import compute_score, decide_tier


async def process_intake(
    request: IntakeRequest, demand_id: str
) -> DemandPayload:
    """Run extraction, normalisation, validation, scoring and payload build."""
    started = perf_counter()
    draft, source, model, warnings = await extract(request)
    normalized = normalize(draft, request, source, model, warnings)
    completeness = assess_completeness(normalized)

    impact = normalized.ratings.impact.value
    urgency = normalized.ratings.urgency.value
    effort = normalized.ratings.effort.value
    score = compute_score(impact, urgency, effort)
    triage = decide_tier(
        impact,
        urgency,
        effort,
        score,
        portfolio_rank=request.portfolio_rank,
        portfolio_size=request.portfolio_size,
    )

    processing_ms = int((perf_counter() - started) * 1000)
    return build_payload(
        demand_id=demand_id,
        request=request,
        normalized=normalized,
        completeness=completeness,
        score=score,
        triage=triage,
        processing_ms=processing_ms,
    )
