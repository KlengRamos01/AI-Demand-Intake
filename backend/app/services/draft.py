"""Permissive internal models for extraction output.

These are deliberately looser than the public contract: the LLM may omit
fields, return numbers as strings or send ``null`` for nested objects. The
normaliser turns a draft into the strict public models.
"""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field, field_validator


class DraftFinance(BaseModel):
    model_config = ConfigDict(extra="ignore")

    currency: str | None = None
    capex: float | None = None
    opex: float | None = None
    benefit: float | None = None
    fiscal_period: str | None = None
    confidence: float | None = None
    source_snippet: str | None = None


class DraftResource(BaseModel):
    model_config = ConfigDict(extra="ignore")

    role: str | None = None
    fte: float | None = None
    fte_min: float | None = None
    fte_max: float | None = None
    duration_weeks: float | None = None
    duration_weeks_min: float | None = None
    duration_weeks_max: float | None = None
    confidence: float | None = None
    unconfirmed: bool | None = None
    source_snippet: str | None = None
    note: str | None = None


class DraftRatings(BaseModel):
    model_config = ConfigDict(extra="ignore")

    impact: float | None = None
    impact_rationale: str | None = None
    urgency: float | None = None
    urgency_rationale: str | None = None
    effort: float | None = None
    effort_rationale: str | None = None


class DraftExtraction(BaseModel):
    model_config = ConfigDict(extra="ignore")

    title: str | None = None
    sponsor: str | None = None
    business_unit: str | None = None
    description: str | None = None
    request_type: str | None = None
    requested_start_date: str | None = None
    requested_end_date: str | None = None
    requester_name: str | None = None
    requester_email: str | None = None
    requester_phone: str | None = None
    finance: DraftFinance = Field(default_factory=DraftFinance)
    resources: list[DraftResource] = Field(default_factory=list)
    strategic_objective_ids: list[str] = Field(default_factory=list)
    ratings: DraftRatings = Field(default_factory=DraftRatings)
    ambiguities: list[str] = Field(default_factory=list)
    field_confidence: dict[str, float] = Field(default_factory=dict)
    evidence: dict[str, str] = Field(default_factory=dict)
    request_type_rationale: str | None = None

    @field_validator("finance", mode="before")
    @classmethod
    def _finance_default(cls, value):
        return value or {}

    @field_validator("ratings", mode="before")
    @classmethod
    def _ratings_default(cls, value):
        return value or {}

    @field_validator(
        "resources", "strategic_objective_ids", "ambiguities", mode="before"
    )
    @classmethod
    def _list_default(cls, value):
        return value or []

    @field_validator("field_confidence", "evidence", mode="before")
    @classmethod
    def _dict_default(cls, value):
        return value or {}


def _inline_schema_refs(
    node: Any, definitions: dict[str, Any]
) -> Any:
    """Inline Pydantic ``$defs``/``$ref`` nodes for Gemini structured output."""
    if isinstance(node, dict):
        if "$ref" in node:
            name = str(node["$ref"]).rsplit("/", 1)[-1]
            target = _inline_schema_refs(definitions[name], definitions)
            merged = dict(target)
            for key, value in node.items():
                if key != "$ref":
                    merged[key] = _inline_schema_refs(value, definitions)
            return merged
        return {
            key: _inline_schema_refs(value, definitions)
            for key, value in node.items()
        }
    if isinstance(node, list):
        return [_inline_schema_refs(item, definitions) for item in node]
    return node


def _clean_schema_node(node: Any) -> Any:
    """Keep the JSON Schema keywords supported by Gemini structured outputs."""
    allowed = {
        "type",
        "properties",
        "items",
        "required",
        "enum",
        "anyOf",
        "description",
        "additionalProperties",
        "format",
    }
    if isinstance(node, dict):
        cleaned: dict[str, Any] = {}
        for key, value in node.items():
            if key not in allowed:
                continue
            if key == "properties" and isinstance(value, dict):
                cleaned[key] = {
                    name: _clean_schema_node(prop)
                    for name, prop in value.items()
                }
            else:
                cleaned[key] = _clean_schema_node(value)
        return cleaned
    if isinstance(node, list):
        return [_clean_schema_node(item) for item in node]
    return node


def draft_extraction_schema() -> dict[str, Any]:
    """Return a Gemini-friendly schema for the extraction draft.

    Pydantic emits ``$defs`` and ``$ref`` for nested models. Gemini accepts
    JSON Schema but is most reliable with inline objects, so resolve the refs
    and drop annotations such as ``title`` and ``default``.
    """
    schema = DraftExtraction.model_json_schema()
    definitions = schema.get("$defs", {})
    inlined = _inline_schema_refs(schema, definitions)
    if isinstance(inlined, dict):
        inlined.pop("$defs", None)
    return _clean_schema_node(inlined)

