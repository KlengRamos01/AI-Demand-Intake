"""Hard completeness gate, waiver handling and tier-decision capture."""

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


def test_missing_required_fields_block_approval_even_with_waiver() -> None:
    body = _parse(
        "incomplete_request.txt",
        {"name": "Sam", "email": "sam@example.com"},
    )
    demand_id = body["meta"]["demand_id"]
    assert body["clarity_demand"]["completeness"]["missing_fields"]

    blocked = client.post(
        f"/api/v1/intake/{demand_id}/approve",
        json={
            "approved_by": "pmo@example.com",
            "waiver_reason": "Trying to bypass the missing fields.",
        },
    )
    assert blocked.status_code == 409
    detail = blocked.json()["detail"]
    assert detail["code"] == "required_fields_missing"
    assert "sponsor" in detail["missing_fields"]

    final = client.get(f"/api/v1/intake/{demand_id}").json()
    assert final["review"]["status"] == "pending_pmo_review"
    actions = [entry["action"] for entry in final["clarity_demand"]["audit_log"]]
    assert "approval_blocked" in actions
    assert "pmo_approved" not in actions


def test_ambiguous_contact_requires_waiver_then_records_it() -> None:
    body = _parse("complete_request.txt", requester=None)
    demand_id = body["meta"]["demand_id"]
    completeness = body["clarity_demand"]["completeness"]
    assert completeness["is_complete"] is True
    assert [item["field"] for item in completeness["follow_up_brief"]] == [
        "requester.contact"
    ]

    blocked = client.post(
        f"/api/v1/intake/{demand_id}/approve",
        json={"approved_by": "pmo@example.com"},
    )
    assert blocked.status_code == 409
    assert blocked.json()["detail"]["code"] == "waiver_required"

    approved = client.post(
        f"/api/v1/intake/{demand_id}/approve",
        json={
            "approved_by": "pmo@example.com",
            "waiver_reason": "Requester contact confirmed verbally by the sponsor.",
        },
    )
    assert approved.status_code == 200
    response = approved.json()
    assert response["waiver_applied"] is True
    assert response["review"]["waiver_applied"] is True
    assert "waiver" in response["message"].lower()

    final = client.get(f"/api/v1/intake/{demand_id}").json()
    actions = [entry["action"] for entry in final["clarity_demand"]["audit_log"]]
    assert actions.count("approval_blocked") >= 1
    assert "approval_with_waiver" in actions
    assert actions[-1] == "pmo_approved"
    decision = final["clarity_demand"]["tier_decision"]
    assert decision["recommended_tier"] == decision["confirmed_tier"]
    assert decision["overridden"] is False


def test_tier_override_requires_reason_code() -> None:
    body = _parse(
        "complete_request.txt",
        {"name": "Dana", "email": "dana@example.com"},
    )
    demand_id = body["meta"]["demand_id"]
    current = body["clarity_demand"]["triage"]["tier"]
    target = "P2" if current != "P2" else "P3"

    missing_reason = client.post(
        f"/api/v1/intake/{demand_id}/approve",
        json={"approved_by": "pmo@example.com", "confirmed_tier": target},
    )
    assert missing_reason.status_code == 422
    assert "override reason code" in missing_reason.json()["detail"].lower()

    approved = client.post(
        f"/api/v1/intake/{demand_id}/approve",
        json={
            "approved_by": "pmo@example.com",
            "confirmed_tier": target,
            "override_reason_code": "strategic_priority",
            "notes": "Board priority changed this quarter.",
        },
    )
    assert approved.status_code == 200
    final = client.get(f"/api/v1/intake/{demand_id}").json()["clarity_demand"]
    decision = final["tier_decision"]
    assert decision["recommended_tier"] == current
    assert decision["confirmed_tier"] == target
    assert decision["overridden"] is True
    assert decision["override_reason_code"] == "strategic_priority"
    assert decision["note"] == "Board priority changed this quarter."
    assert "tier_overridden" in [
        entry["action"] for entry in final["audit_log"]
    ]


def test_rating_corrections_update_score_and_are_recorded() -> None:
    body = _parse(
        "complete_request.txt",
        {"name": "Dana", "email": "dana@example.com"},
    )
    demand_id = body["meta"]["demand_id"]
    demand = body["clarity_demand"]
    ratings = demand["ratings"]
    edited_ratings = {
        "impact": {
            "value": 5.0,
            "rationale": ratings["impact"]["rationale"],
        },
        "urgency": {
            "value": 5.0,
            "rationale": ratings["urgency"]["rationale"],
        },
        "effort": {
            "value": 3.0,
            "rationale": ratings["effort"]["rationale"],
        },
    }

    approved = client.post(
        f"/api/v1/intake/{demand_id}/approve",
        json={
            "approved_by": "pmo@example.com",
            "confirmed_values": {"ratings": edited_ratings},
        },
    )
    assert approved.status_code == 200
    final = client.get(f"/api/v1/intake/{demand_id}").json()["clarity_demand"]
    assert final["ratings"]["urgency"]["value"] == 5.0
    assert final["priority_score"] == round((5.0 + 5.0) / 3.0, 2)
    decision = final["tier_decision"]
    assert decision["ratings_corrected"] is True
    assert "ratings.urgency" in decision["corrected_fields"]


def test_calibration_report_summarises_overrides() -> None:
    first = _parse("complete_request.txt", {"name": "Dana", "email": "dana@example.com"})
    first_id = first["meta"]["demand_id"]
    first_tier = first["clarity_demand"]["triage"]["tier"]
    override_tier = "P2" if first_tier != "P2" else "P3"
    assert (
        client.post(
            f"/api/v1/intake/{first_id}/approve",
            json={
                "approved_by": "pmo@example.com",
                "confirmed_tier": override_tier,
                "override_reason_code": "risk_compliance",
            },
        ).status_code
        == 200
    )

    second = _parse("complete_request.txt", {"name": "Sam", "email": "sam@example.com"})
    second_id = second["meta"]["demand_id"]
    assert (
        client.post(
            f"/api/v1/intake/{second_id}/approve",
            json={"approved_by": "pmo@example.com"},
        ).status_code
        == 200
    )

    report = client.get("/api/v1/meta/calibration-report")
    assert report.status_code == 200
    body = report.json()
    assert body["reviewed_count"] == 2
    assert body["approved_count"] == 2
    assert body["override_count"] == 1
    assert body["match_rate"] == 0.5
    assert body["by_reason_code"] == {"risk_compliance": 1}
    assert body["disagreements"] == [
        {
            "recommended_tier": first_tier,
            "confirmed_tier": override_tier,
            "count": 1,
        }
    ]
