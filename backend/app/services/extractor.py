"""Extraction orchestration: LLM first, deterministic fallback for gaps."""

from __future__ import annotations

from pydantic import ValidationError

from ..config import settings
from ..schemas.common import ExtractionSource
from ..schemas.intake import IntakeRequest
from .draft import DraftExtraction, draft_extraction_schema
from .fallback import fallback_extract
from .llm_client import GeminiClient, LLMError
from .prompts import SYSTEM_PROMPT, build_user_prompt
from .reference_data import strategic_objectives

SCALAR_FIELDS = (
    "title",
    "sponsor",
    "business_unit",
    "description",
    "request_type",
    "requested_start_date",
    "requested_end_date",
    "requester_name",
    "requester_email",
    "requester_phone",
)
FINANCE_FIELDS = (
    "currency",
    "capex",
    "opex",
    "benefit",
    "fiscal_period",
    "confidence",
    "source_snippet",
)
RATING_FIELDS = (
    "impact",
    "impact_rationale",
    "urgency",
    "urgency_rationale",
    "effort",
    "effort_rationale",
)


def merge_drafts(
    primary: DraftExtraction, secondary: DraftExtraction
) -> tuple[DraftExtraction, set[str]]:
    """Fill gaps in ``primary`` (the model) from ``secondary`` (the fallback)."""
    data = primary.model_dump()
    used_fallback: set[str] = set()

    for field in SCALAR_FIELDS:
        if data.get(field) in (None, "", []):
            value = getattr(secondary, field)
            if value not in (None, "", []):
                data[field] = value
                used_fallback.add(field)

    finance = dict(data.get("finance") or {})
    for key in FINANCE_FIELDS:
        if finance.get(key) in (None, "", 0):
            value = getattr(secondary.finance, key)
            if value not in (None, "", 0):
                finance[key] = value
                used_fallback.add(f"finance.{key}")
    data["finance"] = finance

    if not data.get("resources") and secondary.resources:
        data["resources"] = [item.model_dump() for item in secondary.resources]
        used_fallback.add("resources")

    if not data.get("strategic_objective_ids") and secondary.strategic_objective_ids:
        data["strategic_objective_ids"] = list(secondary.strategic_objective_ids)
        used_fallback.add("strategic_objective_ids")

    ratings = dict(data.get("ratings") or {})
    for key in RATING_FIELDS:
        if ratings.get(key) in (None, ""):
            value = getattr(secondary.ratings, key)
            if value not in (None, ""):
                ratings[key] = value
                used_fallback.add(f"ratings.{key}")
    data["ratings"] = ratings

    data["evidence"] = {
        **secondary.evidence,
        **(primary.evidence or {}),
    }
    data["field_confidence"] = {
        **secondary.field_confidence,
        **(primary.field_confidence or {}),
    }
    data["ambiguities"] = list(
        dict.fromkeys([*(primary.ambiguities or []), *(secondary.ambiguities or [])])
    )

    return DraftExtraction.model_validate(data), used_fallback


async def extract(
    request: IntakeRequest,
) -> tuple[DraftExtraction, ExtractionSource, str | None, list[str]]:
    """Return a draft, its provenance, the model name and warnings."""
    fallback = fallback_extract(request)
    warnings: list[str] = []

    if not settings.llm_configured:
        warnings.append(
            "GEMINI_API_KEY is not configured or the LLM is disabled; "
            "used the deterministic fallback parser."
        )
        return fallback, ExtractionSource.FALLBACK, None, warnings

    try:
        completion = await GeminiClient(settings).complete_json(
            SYSTEM_PROMPT,
            build_user_prompt(request, strategic_objectives()),
            schema=draft_extraction_schema(),
        )
        llm_draft = DraftExtraction.model_validate(completion.data)
        merged, used_fallback = merge_drafts(llm_draft, fallback)
        source = (
            ExtractionSource.HYBRID if used_fallback else ExtractionSource.LLM
        )
        if used_fallback:
            warnings.append(
                "The model omitted some fields; the fallback filled "
                f"{len(used_fallback)}: {', '.join(sorted(used_fallback))}."
            )
        return merged, source, completion.model, warnings
    except (LLMError, ValidationError) as exc:
        warnings.append(
            f"LLM extraction failed ({exc}); used the deterministic fallback parser."
        )
        return fallback, ExtractionSource.FALLBACK, None, warnings
