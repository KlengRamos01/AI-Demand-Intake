"""Dry-run validate a saved DemandPayload JSON file against the Clarity mapping.

Usage:
    .venv/bin/python scripts/validate_clarity_mapping.py path/to/payload.json
    .venv/bin/python scripts/validate_clarity_mapping.py --check-fixture

The script never submits anything to Clarity. Exit code 0 means valid (or the
fixture matches the mapping); 1 means validation errors.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.schemas.clarity import DemandPayload  # noqa: E402
from app.services.clarity_mapping import validate_clarity_payload  # noqa: E402
from app.services.reference_data import clarity_field_mapping  # noqa: E402


def check_fixture(path: Path) -> int:
    mapping = clarity_field_mapping()
    fixture = json.loads(path.read_text(encoding="utf-8"))
    record = fixture.get("example_import", {})
    missing = [
        spec["target"]
        for spec in mapping.get("fields", {}).values()
        if spec["target"] not in record
    ]
    if missing:
        print("Fixture is missing mapped targets: " + ", ".join(missing))
        return 1
    print(
        f"Fixture matches mapping v{mapping.get('mapping_version')}: "
        f"{len(mapping.get('fields', {}))} targets present."
    )
    return 0


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "payload",
        nargs="?",
        help="Path to a saved DemandPayload JSON file.",
    )
    parser.add_argument(
        "--check-fixture",
        action="store_true",
        help="Check the sandbox fixture includes every mapped target.",
    )
    args = parser.parse_args()

    if args.check_fixture:
        return check_fixture(
            ROOT / "samples" / "clarity_sandbox_import.json"
        )
    if not args.payload:
        parser.error("provide a payload JSON file or --check-fixture")

    payload = DemandPayload.model_validate_json(
        Path(args.payload).read_text(encoding="utf-8")
    )
    result = validate_clarity_payload(payload)
    print(json.dumps(result.model_dump(mode="json"), indent=2))
    return 0 if result.validation_status == "valid" else 1


if __name__ == "__main__":
    raise SystemExit(main())
