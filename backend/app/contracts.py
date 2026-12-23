"""Single source of truth for the CA Clarity demand contract.

The Pydantic model is the canonical definition for the v1 contract. The
confirmed schema is served by default from
``app/data/clarity_demand_schema.confirmed.json``. Set
``CLARITY_SCHEMA_SOURCE=mock`` for the generated development mock, or point
``CLARITY_SCHEMA_PATH`` at a newer confirmed JSON Schema.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .config import settings
from .schemas.clarity import ClarityDemand

CLARITY_SCHEMA_ID = "https://example.local/schemas/clarity-demand.mock.v1.json"
CLARITY_SCHEMA_TITLE = "CA Clarity Demand (mock v1)"
CLARITY_SCHEMA_DESCRIPTION = (
    "MOCK contract for the clarity_demand object produced by the plug-in. "
    "It is a stand-in pending confirmation of the CA Clarity version and demand "
    "object schema (PRD open item). Replace this schema with the confirmed one "
    "before integrating with a real Clarity instance."
)


def mock_clarity_demand_json_schema() -> dict[str, Any]:
    """Return the generated mock Clarity demand JSON Schema."""
    schema = ClarityDemand.model_json_schema()
    schema["$schema"] = "https://json-schema.org/draft/2020-12/schema"
    schema["$id"] = CLARITY_SCHEMA_ID
    schema["title"] = CLARITY_SCHEMA_TITLE
    schema["description"] = CLARITY_SCHEMA_DESCRIPTION
    return schema


def confirmed_clarity_demand_json_schema() -> dict[str, Any]:
    """Return the generated confirmed v1 Clarity demand JSON Schema."""
    schema = ClarityDemand.model_json_schema()
    schema["$schema"] = "https://json-schema.org/draft/2020-12/schema"
    schema["$id"] = "https://example.local/schemas/clarity-demand.v1.json"
    schema["title"] = "CA Clarity Demand (v1)"
    schema["description"] = (
        "Confirmed CA Clarity demand contract for the plug-in v1. "
        "The field set is confirmed for the v1 reference implementation."
    )
    return schema


def load_confirmed_clarity_schema(path: Path) -> dict[str, Any]:
    """Load and sanity-check the confirmed Clarity schema file."""
    if not path.exists():
        raise FileNotFoundError(
            f"CLARITY_SCHEMA_PATH '{path}' does not exist. Provide the confirmed "
            "CA Clarity demand JSON Schema or set CLARITY_SCHEMA_SOURCE=mock."
        )
    schema = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(schema, dict) or schema.get("type") != "object":
        raise ValueError(
            f"CLARITY_SCHEMA_PATH '{path}' must contain a JSON Schema object."
        )
    schema.setdefault("$schema", "https://json-schema.org/draft/2020-12/schema")
    return schema


def clarity_demand_json_schema() -> dict[str, Any]:
    """Return the active Clarity demand JSON Schema."""
    if settings.clarity_schema_source == "clarity":
        path = settings.clarity_schema_path
        if path is None:
            raise ValueError(
                "CLARITY_SCHEMA_SOURCE=clarity requires CLARITY_SCHEMA_PATH to "
                "point at the confirmed Clarity demand JSON Schema."
            )
        if not path.is_absolute():
            path = Path(__file__).resolve().parents[1] / path
        return load_confirmed_clarity_schema(path)
    return mock_clarity_demand_json_schema()
