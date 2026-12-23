"""Assemble the final Clarity-ready payload with traceability and audit."""

from __future__ import annotations

from datetime import datetime, timezone

from ..config import settings
from ..schemas.clarity import (
    ClarityDemand,
    Completeness,
    DemandPayload,
    PayloadMeta,
    ReviewState,
    Triage,
)
from ..schemas.common import (
    AuditEntry,
    ExtractionSource,
    ReviewStatus,
    TraceabilityEntry,
)
from ..schemas.intake import IntakeRequest
from .normalize import NormalizedExtraction


def build_traceability(
    evidence: dict[str, str], raw_text: str, method: str
) -> list[TraceabilityEntry]:
    entries: list[TraceabilityEntry] = []
    for field, snippet in evidence.items():
        if not snippet:
            continue
        index = raw_text.find(snippet)
        entries.append(
            TraceabilityEntry(
                field=field,
                source_snippet=snippet[:300],
                start=index if index >= 0 else None,
                end=index + len(snippet) if index >= 0 else None,
                method=method if method in {"llm", "fallback"} else "fallback",
                confidence=0.8 if index >= 0 else 0.5,
            )
        )
    if not entries:
        entries.append(
            TraceabilityEntry(
                field="description",
                source_snippet=raw_text[:200],
                start=0,
                end=min(len(raw_text), 200),
                method="fallback",
                confidence=0.5,
            )
        )
    return entries


def build_payload(
    *,
    demand_id: str,
    request: IntakeRequest,
    normalized: NormalizedExtraction,
    completeness: Completeness,
    score: float,
    triage: Triage,
    created_at: datetime | None = None,
    processing_ms: int | None = None,
) -> DemandPayload:
    now = created_at or datetime.now(timezone.utc)
    method = (
        "llm"
        if normalized.extraction_source
        in {ExtractionSource.LLM, ExtractionSource.HYBRID}
        else "fallback"
    )
    traceability = build_traceability(
        normalized.evidence, request.raw_text, method
    )
    audit_log = [
        AuditEntry(
            timestamp=now,
            actor="system",
            action="request_received",
            notes=f"Request received via {request.source_channel}.",
        ),
        AuditEntry(
            timestamp=now,
            actor="system",
            action="fields_extracted",
            notes=(
                f"Extraction source: {normalized.extraction_source.value}. "
                f"Model: {normalized.model or 'deterministic fallback'}."
            ),
        ),
        AuditEntry(
            timestamp=now,
            actor="system",
            action="completeness_checked",
            notes=(
                f"{len(completeness.missing_fields)} required field(s) missing; "
                f"flagged_to_analyst={completeness.flagged_to_analyst}."
            ),
        ),
        AuditEntry(
            timestamp=now,
            actor="system",
            action="priority_scored",
            notes=(
                f"Score {score:.2f}; tier {triage.tier.value} "
                f"({triage.basis})."
            ),
        ),
        AuditEntry(
            timestamp=now,
            actor="system",
            action="payload_generated",
            notes=(
                "Payload generated and held at the PMO review gate. "
                "Nothing was submitted to Clarity."
            ),
        ),
    ]

    demand = ClarityDemand(
        demand_id=demand_id,
        name=normalized.title or "Untitled demand request",
        description=normalized.description or request.raw_text[:1000],
        sponsor=normalized.sponsor,
        business_unit=normalized.business_unit,
        request_type=normalized.request_type,
        requested_start_date=normalized.start_date,
        requested_end_date=normalized.end_date,
        status=ReviewStatus.PENDING,
        priority_score=score,
        ratings=normalized.ratings,
        triage=triage,
        strategic_objectives=normalized.objectives,
        financial_forecast=normalized.finance,
        resources=normalized.resources,
        completeness=completeness,
        traceability=traceability,
        audit_log=audit_log,
    )
    meta = PayloadMeta(
        demand_id=demand_id,
        created_at=now,
        schema_source=settings.clarity_schema_source,
        extraction_source=normalized.extraction_source,
        model=normalized.model,
        pipeline_version=settings.pipeline_version,
        processing_ms=processing_ms,
        warnings=normalized.warnings,
    )
    return DemandPayload(
        meta=meta, clarity_demand=demand, review=ReviewState()
    )
