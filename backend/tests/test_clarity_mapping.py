"""Clarity field mapping, fixture and dry-run validation tests."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app
from app.repositories.memory_store import store

SAMPLES = Path(__file__).resolve().parents[1] / "samples"
client = TestClient(app)


@pytest.fixture(autouse=True)
def offline_mode(monkeypatch):
    monkeypatch.setattr(settings, "gemini_api_key", None)
    monkeypatch.setattr(settings, "llm_enabled", False)
    store.clear()
    yield
    store.clear()


def _parse(name: str, requester: dict | None = None) -> dict:
    response = client.post(
        "/api/v1/intake/parse",
        json={
            "raw_text": (SAMPLES / name).read_text(encoding="utf-8"),
            "source_channel": "email",
            "requester": requester,
        },
    )
    assert response.status_code == 200
    return response.json()


def test_clarity_mapping_endpoint_and_fixture_cover_every_target() -> None:
    mapping = client.get("/api/v1/meta/clarity-mapping")
    assert mapping.status_code == 200
    document = mapping.json()
    assert document["mapping_version"] == "1.0.0"
    assert document["lookups"]["request_type"]["new_capability"] == "NEW_CAPABILITY"
    assert document["lookups"]["tier"]["DEFER"] == "DEFER_REVISIT"

    fixture = json.loads(
        (SAMPLES / "clarity_sandbox_import.json").read_text(encoding="utf-8")
    )
    record = fixture["example_import"]
    for spec in document["fields"].values():
        assert spec["target"] in record
    assert record["priorityTierCode"] in document["lookups"]["tier"].values()
    assert record["requestTypeCode"] in document["lookups"]["request_type"].values()


def test_clarity_dry_run_maps_complete_payload_and_tracks_approval() -> None:
    body = _parse(
        "complete_request.txt",
        {
            "name": "Dana Whitfield",
            "email": "dana.whitfield@example.com",
            "business_unit": "Customer Operations",
        },
    )
    demand_id = body["meta"]["demand_id"]

    pending = client.post(f"/api/v1/intake/{demand_id}/clarity-validation")
    assert pending.status_code == 200
    pending_body = pending.json()
    assert pending_body["validation_status"] == "valid"
    assert pending_body["ready_for_import"] is False
    assert pending_body["mapped_record"]["externalDemandId"] == demand_id
    assert pending_body["mapped_record"]["requestTypeCode"] == "NEW_CAPABILITY"
    assert pending_body["mapped_record"]["priorityTierCode"]
    assert any(
        warning["code"] == "not_approved"
        for warning in pending_body["warnings"]
    )

    approved = client.post(
        f"/api/v1/intake/{demand_id}/approve",
        json={"approved_by": "pmo@example.com"},
    )
    assert approved.status_code == 200

    ready = client.post(
        f"/api/v1/intake/{demand_id}/clarity-validation"
    ).json()
    assert ready["validation_status"] == "valid"
    assert ready["ready_for_import"] is True
    assert ready["mapping_version"] == "1.0.0"
    assert ready["schema_source"] == "clarity"


def test_clarity_dry_run_reports_missing_fields_invalid() -> None:
    body = _parse(
        "incomplete_request.txt",
        {"name": "Sam", "email": "sam@example.com"},
    )
    demand_id = body["meta"]["demand_id"]
    result = client.post(
        f"/api/v1/intake/{demand_id}/clarity-validation"
    )
    assert result.status_code == 200
    payload = result.json()
    assert payload["validation_status"] == "invalid"
    assert payload["ready_for_import"] is False
    error_fields = {error["field"] for error in payload["errors"]}
    assert "sponsor" in error_fields
    assert "business_unit" in error_fields
    assert "financial_forecast" in error_fields
    assert any(
        error["code"] == "financial_amount_missing"
        for error in payload["errors"]
    )


def test_clarity_dry_run_missing_demand_returns_404() -> None:
    response = client.post("/api/v1/intake/DEM-9999-9999/clarity-validation")
    assert response.status_code == 404
