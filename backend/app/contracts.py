"""Single source of truth for the mock CA Clarity demand contract.

The Pydantic model is the canonical definition. This module renders it as a
JSON Schema with the mock-schema metadata so that the API endpoint, the
checked-in file and the OpenAPI document cannot drift apart.
"""

from __future__ import annotations

from .schemas.clarity import ClarityDemand

CLARITY_SCHEMA_ID = "https://example.local/schemas/clarity-demand.mock.v1.json"
CLARITY_SCHEMA_TITLE = "CA Clarity Demand (mock v1)"
CLARITY_SCHEMA_DESCRIPTION = (
    "MOCK contract for the clarity_demand object produced by the plug-in. "
    "It is a stand-in pending confirmation of the CA Clarity version and demand "
    "object schema (PRD open item). Replace this schema with the confirmed one "
    "before integrating with a real Clarity instance."
)


def clarity_demand_json_schema() -> dict:
    """Return the mock Clarity demand JSON Schema."""
    schema = ClarityDemand.model_json_schema()
    schema["$schema"] = "https://json-schema.org/draft/2020-12/schema"
    schema["$id"] = CLARITY_SCHEMA_ID
    schema["title"] = CLARITY_SCHEMA_TITLE
    schema["description"] = CLARITY_SCHEMA_DESCRIPTION
    return schema
