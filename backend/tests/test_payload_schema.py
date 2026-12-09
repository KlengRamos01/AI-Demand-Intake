"""Validate a generated payload against the mock Clarity JSON Schema."""

from __future__ import annotations

from pathlib import Path

import jsonschema
import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.contracts import clarity_demand_json_schema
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


def test_clarity_demand_matches_mock_schema() -> None:
    response = client.post(
        "/api/v1/intake/parse",
        json={
            "raw_text": (SAMPLES / "complete_request.txt").read_text(encoding="utf-8"),
            "source_channel": "email",
            "requester": {
                "name": "Dana Whitfield",
                "email": "dana.whitfield@example.com",
                "phone": "+1 555 0100",
                "business_unit": "Customer Operations",
            },
        },
    )
    assert response.status_code == 200
    demand = response.json()["clarity_demand"]
    jsonschema.validate(
        instance=demand,
        schema=clarity_demand_json_schema(),
    )
