"""Contract and reference-data smoke tests for Phase 1."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["schema_source"] == "mock"


def test_root_banner() -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert response.json()["docs"] == "/docs"


def test_strategic_objectives() -> None:
    response = client.get("/api/v1/strategic-objectives")
    assert response.status_code == 200
    body = response.json()
    assert len(body["objectives"]) >= 5
    assert all({"id", "name"} <= set(item) for item in body["objectives"])


def test_scoring_rubric() -> None:
    response = client.get("/api/v1/meta/scoring-rubric")
    assert response.status_code == 200
    body = response.json()
    assert body["formula"] == "(impact + urgency) / effort"
    assert {tier["id"] for tier in body["tiers"]} == {"P1", "P2", "P3", "P4", "DROP"}


def test_clarity_schema_is_generated() -> None:
    response = client.get("/api/v1/schema/clarity-demand")
    assert response.status_code == 200
    body = response.json()
    assert body["title"] == "CA Clarity Demand (mock v1)"
    assert "properties" in body
    assert "priority_score" in body["properties"]


def test_openapi_contains_reference_endpoints() -> None:
    spec = client.get("/openapi.json").json()
    paths = spec["paths"]
    assert "/api/v1/strategic-objectives" in paths
    assert "/api/v1/schema/clarity-demand" in paths
    assert "/api/v1/meta/scoring-rubric" in paths
