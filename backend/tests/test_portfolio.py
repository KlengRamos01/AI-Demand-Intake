"""Portfolio batch ranking tests."""

from __future__ import annotations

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


def _parse_complete() -> str:
    response = client.post(
        "/api/v1/intake/parse",
        json={
            "raw_text": (SAMPLES / "complete_request.txt").read_text(encoding="utf-8"),
            "source_channel": "email",
            "requester": {
                "name": "Dana Whitfield",
                "email": "dana.whitfield@example.com",
                "business_unit": "Customer Operations",
            },
        },
    )
    assert response.status_code == 200
    return response.json()["meta"]["demand_id"]


def test_portfolio_rank_assigns_p1_to_top_fraction_and_updates_payloads() -> None:
    ids = [_parse_complete() for _ in range(3)]
    response = client.post(
        "/api/v1/intake/portfolio-rank",
        json={"demand_ids": ids, "top_fraction": 0.5},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["portfolio_size"] == 3
    assert body["top_count"] == 1
    assert body["top_fraction"] == 0.5
    assert body["tie_break_order"][0] == "priority_score desc"
    assert [item["rank"] for item in body["items"]] == [1, 2, 3]
    assert body["items"][0]["tier"] == "P1"
    assert body["items"][0]["basis"] == "rule"
    assert body["items"][0]["portfolio_percentile"] == 33.33
    assert all(item["tier"] != "P1" for item in body["items"][1:])

    stored = client.get(f"/api/v1/intake/{ids[0]}").json()["clarity_demand"]
    assert stored["triage"]["portfolio_rank"] == 1
    assert stored["triage"]["portfolio_size"] == 3
    assert stored["triage"]["tier"] == "P1"
    assert "portfolio_ranked" in [
        entry["action"] for entry in stored["audit_log"]
    ]


def test_portfolio_rank_defaults_to_all_stored_demands() -> None:
    ids = [_parse_complete() for _ in range(2)]
    response = client.post("/api/v1/intake/portfolio-rank", json={})
    assert response.status_code == 200
    body = response.json()
    assert body["portfolio_size"] == 2
    assert {item["demand_id"] for item in body["items"]} == set(ids)


def test_portfolio_rank_validation_errors() -> None:
    demand_id = _parse_complete()
    assert (
        client.post(
            "/api/v1/intake/portfolio-rank",
            json={"demand_ids": [demand_id, "DEM-9999-9999"]},
        ).status_code
        == 404
    )
    assert (
        client.post(
            "/api/v1/intake/portfolio-rank",
            json={"demand_ids": [demand_id, demand_id]},
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/intake/portfolio-rank",
            json={"demand_ids": []},
        ).status_code
        == 422
    )
