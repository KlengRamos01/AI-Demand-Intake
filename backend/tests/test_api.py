"""API tests for the intake pipeline and review gate."""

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


def _payload(name: str, requester: dict | None = None) -> dict:
    return {
        "raw_text": (SAMPLES / name).read_text(encoding="utf-8"),
        "source_channel": "email",
        "requester": requester
        or {
            "name": "Dana Whitfield",
            "email": "dana.whitfield@example.com",
            "phone": "+1 555 0100",
            "business_unit": "Customer Operations",
        },
    }


def test_parse_get_list_and_approve() -> None:
    response = client.post("/api/v1/intake/parse", json=_payload("complete_request.txt"))
    assert response.status_code == 200
    body = response.json()

    assert body["meta"]["extraction_source"] == "fallback"
    assert body["review"]["status"] == "pending_pmo_review"
    demand = body["clarity_demand"]
    assert demand["completeness"]["is_complete"] is True

    ratings = demand["ratings"]
    expected_score = round(
        (ratings["impact"]["value"] + ratings["urgency"]["value"])
        / ratings["effort"]["value"],
        2,
    )
    assert demand["priority_score"] == expected_score
    assert demand["triage"]["tier"] in {"P1", "P2", "P3", "P4", "DEFER", "DROP"}

    demand_id = body["meta"]["demand_id"]
    fetched = client.get(f"/api/v1/intake/{demand_id}")
    assert fetched.status_code == 200
    assert fetched.json()["meta"]["demand_id"] == demand_id

    current_tier = demand["triage"]["tier"]
    override_tier = "P2" if current_tier != "P2" else "P3"
    approved = client.post(
        f"/api/v1/intake/{demand_id}/approve",
        json={
            "approved_by": "pmo@example.com",
            "confirmed_tier": override_tier,
            "override_reason_code": "strategic_priority",
            "notes": "Tier confirmed by the PMO.",
        },
    )
    assert approved.status_code == 200
    assert approved.json()["review"]["status"] == "approved"

    listed = client.get("/api/v1/intake")
    assert listed.status_code == 200
    assert demand_id in [item["demand_id"] for item in listed.json()["items"]]

    final = client.get(f"/api/v1/intake/{demand_id}").json()
    actions = [entry["action"] for entry in final["clarity_demand"]["audit_log"]]
    assert "tier_overridden" in actions
    assert "pmo_approved" in actions


def _values_from_demand(demand: dict) -> dict:
    return {
        "name": demand["name"],
        "description": demand["description"],
        "sponsor": demand["sponsor"],
        "business_unit": demand["business_unit"],
        "request_type": demand["request_type"],
        "requested_start_date": demand["requested_start_date"],
        "requested_end_date": demand["requested_end_date"],
        "financial_forecast": {
            "currency": demand["financial_forecast"]["currency"],
            "fiscal_period": demand["financial_forecast"]["fiscal_period"],
            "capex": demand["financial_forecast"]["capex"],
            "opex": demand["financial_forecast"]["opex"],
            "benefit": demand["financial_forecast"]["benefit"],
        },
        "resources": demand["resources"],
    }


def test_approve_accepts_values_and_tier_together() -> None:
    response = client.post(
        "/api/v1/intake/parse", json=_payload("complete_request.txt")
    )
    body = response.json()
    demand_id = body["meta"]["demand_id"]
    demand = body["clarity_demand"]

    approved = client.post(
        f"/api/v1/intake/{demand_id}/approve",
        json={
            "approved_by": "pmo@example.com",
            "confirmed_tier": demand["triage"]["tier"],
            "confirmed_values": _values_from_demand(demand),
        },
    )
    assert approved.status_code == 200

    final = client.get(f"/api/v1/intake/{demand_id}").json()["clarity_demand"]
    actions = [entry["action"] for entry in final["audit_log"]]
    assert "values_confirmed" in actions
    assert "pmo_approved" in actions


def test_approve_applies_corrections_and_rechecks_completeness() -> None:
    response = client.post(
        "/api/v1/intake/parse",
        json=_payload(
            "incomplete_request.txt",
            {"name": "Sam", "email": "sam@example.com"},
        ),
    )
    body = response.json()
    demand_id = body["meta"]["demand_id"]
    demand = body["clarity_demand"]

    edits = _values_from_demand(demand)
    edits.update(
        {
            "name": "Reporting improvement",
            "sponsor": "Priya Raman",
            "business_unit": "Customer Operations",
            "requested_start_date": "2027-01-01",
            "requested_end_date": "2027-06-30",
            "financial_forecast": {
                "currency": "USD",
                "fiscal_period": "FY2027-Q1",
                "capex": 0,
                "opex": 50000,
                "benefit": 120000,
            },
            "resources": [
                {
                    "role": "Developer",
                    "fte_min": 1,
                    "fte_max": 2,
                    "duration_weeks_min": 4,
                    "duration_weeks_max": 8,
                    "confidence": 0.5,
                    "unconfirmed": True,
                }
            ],
        }
    )

    approved = client.post(
        f"/api/v1/intake/{demand_id}/approve",
        json={
            "approved_by": "pmo@example.com",
            "confirmed_tier": "P2",
            "override_reason_code": "data_quality",
            "confirmed_values": edits,
        },
    )
    assert approved.status_code == 200

    final = client.get(f"/api/v1/intake/{demand_id}").json()["clarity_demand"]
    assert final["name"] == "Reporting improvement"
    assert final["sponsor"] == "Priya Raman"
    assert final["business_unit"] == "Customer Operations"
    assert final["requested_start_date"] == "2027-01-01"
    assert final["financial_forecast"]["benefit"] == 120000
    assert final["financial_forecast"]["unconfirmed"] is False
    assert final["resources"][0]["unconfirmed"] is False
    assert final["triage"]["tier"] == "P2"

    actions = [entry["action"] for entry in final["audit_log"]]
    assert "values_corrected" in actions
    assert "tier_overridden" in actions
    assert "pmo_approved" in actions

    completeness = final["completeness"]
    assert "sponsor" not in completeness["missing_fields"]
    assert "business_unit" not in completeness["missing_fields"]
    assert "financial_forecast.amount" not in completeness["missing_fields"]


def test_incomplete_request_returns_pmo_brief() -> None:
    response = client.post(
        "/api/v1/intake/parse",
        json=_payload(
            "incomplete_request.txt",
            {"name": "Sam", "email": "sam@example.com"},
        ),
    )
    assert response.status_code == 200
    completeness = response.json()["clarity_demand"]["completeness"]
    assert completeness["is_complete"] is False
    assert completeness["flagged_to_analyst"] is True
    assert completeness["missing_fields"]
    assert all(item["question"] for item in completeness["follow_up_brief"])


def test_missing_demand_returns_404() -> None:
    assert client.get("/api/v1/intake/DEM-9999-9999").status_code == 404
    assert (
        client.post(
            "/api/v1/intake/DEM-9999-9999/approve",
            json={"approved_by": "pmo@example.com"},
        ).status_code
        == 404
    )
