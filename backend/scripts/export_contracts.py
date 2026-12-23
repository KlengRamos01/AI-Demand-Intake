#!/usr/bin/env python3
"""Generate the checked-in contract artefacts from the FastAPI app.

Run this after any change to the Pydantic models or routes:

    python scripts/export_contracts.py

It writes:

* ``openapi.yaml`` and ``openapi.json`` at the backend root
* ``app/data/clarity_demand_schema.json`` (the generated mock Clarity schema)
* ``app/data/clarity_demand_schema.confirmed.json`` (the generated confirmed v1 schema)
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.contracts import (  # noqa: E402
    confirmed_clarity_demand_json_schema,
    mock_clarity_demand_json_schema,
)
from app.main import app  # noqa: E402


def export_clarity_schema() -> Path:
    output = ROOT / "app" / "data" / "clarity_demand_schema.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(mock_clarity_demand_json_schema(), indent=2) + "\n",
        encoding="utf-8",
    )
    confirmed = ROOT / "app" / "data" / "clarity_demand_schema.confirmed.json"
    confirmed.write_text(
        json.dumps(confirmed_clarity_demand_json_schema(), indent=2) + "\n",
        encoding="utf-8",
    )
    return output


def export_openapi() -> tuple[Path, Path]:
    spec = app.openapi()
    yaml_path = ROOT / "openapi.yaml"
    json_path = ROOT / "openapi.json"
    yaml_path.write_text(
        yaml.safe_dump(spec, sort_keys=False, allow_unicode=True), encoding="utf-8"
    )
    json_path.write_text(json.dumps(spec, indent=2) + "\n", encoding="utf-8")
    return yaml_path, json_path


def main() -> None:
    schema_path = export_clarity_schema()
    yaml_path, json_path = export_openapi()
    confirmed_path = (
        ROOT / "app" / "data" / "clarity_demand_schema.confirmed.json"
    )
    for path in (schema_path, confirmed_path, yaml_path, json_path):
        print(f"Wrote {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
