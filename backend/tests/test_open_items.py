"""Tests for configurable resolution of the open PRD confirmation items."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import settings
from app.main import app
from app.services import scorer
from app.services.reference_data import clear_reference_data_cache

client = TestClient(app)


def test_open_items_report_all_confirmed() -> None:
    response = client.get("/api/v1/meta/open-items")
    assert response.status_code == 200
    body = response.json()
    assert body["ready"] is True
    assert body["resolved_count"] == body["total_count"]
    ids = {item["id"] for item in body["items"]}
    assert {
        "clarity_schema",
        "strategic_objectives",
        "rating_definitions",
        "midrange_tiers",
        "p1_portfolio_ranking",
        "baseline_metrics",
    } <= ids
    assert all(item["resolved"] is True for item in body["items"])
    assert all(item["status"] == "confirmed" for item in body["items"])


def test_mock_schema_mode_reports_schema_item_open(monkeypatch) -> None:
    monkeypatch.setattr(settings, "clarity_schema_source", "mock")
    body = client.get("/api/v1/meta/open-items").json()
    assert body["ready"] is False
    schema_item = next(
        item for item in body["items"] if item["id"] == "clarity_schema"
    )
    assert schema_item["status"] == "mock"
    assert schema_item["resolved"] is False


def test_baseline_metrics_endpoint() -> None:
    response = client.get("/api/v1/meta/baseline-metrics")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "confirmed"
    metric_ids = {metric["id"] for metric in body["metrics"]}
    assert metric_ids == {
        "first_pass_completeness",
        "time_to_triage_ready",
        "analyst_rework_rate",
    }
    assert all(metric["baseline_status"] for metric in body["metrics"])


def test_midrange_policy_is_data_driven_and_confirmed(monkeypatch) -> None:
    score = scorer.compute_score(3.0, 4.0, 2.0)
    confirmed = scorer.decide_tier(3.0, 4.0, 2.0, score)
    assert confirmed.tier.value == "P2"
    assert confirmed.basis == "rule"
    assert "provisional" not in (confirmed.rationale or "").lower()

    monkeypatch.setattr(
        scorer,
        "midrange_policy",
        lambda: {
            "status": "provisional",
            "rules": [
                {"min_score": 3.0, "max_effort_exclusive": 4.5, "tier": "P2"},
                {"min_score": 0, "tier": "P4"},
            ],
        },
    )
    provisional = scorer.decide_tier(3.0, 4.0, 2.0, score)
    assert provisional.basis == "provisional_score_band"


def test_p1_proxy_can_be_confirmed_as_score_rule(monkeypatch) -> None:
    score = scorer.compute_score(5.0, 5.0, 3.0)
    confirmed = scorer.decide_tier(5.0, 5.0, 3.0, score)
    assert confirmed.tier.value == "P1"
    assert confirmed.basis == "rule"
    assert confirmed.portfolio_rank_required is False

    monkeypatch.setattr(
        scorer,
        "p1_policy",
        lambda: {
            "status": "single_request_proxy",
            "score_rule": {
                "min_impact": 4.5,
                "min_urgency": 4.5,
                "max_effort_exclusive": 4.5,
            },
        },
    )
    proxy = scorer.decide_tier(5.0, 5.0, 3.0, score)
    assert proxy.tier.value == "P1"
    assert proxy.basis == "single_request_proxy"
    assert proxy.portfolio_rank_required is True


def test_portfolio_rank_drives_p1_without_proxy_flag() -> None:
    score = scorer.compute_score(4.0, 4.0, 4.0)
    top = scorer.decide_tier(
        4.0, 4.0, 4.0, score, portfolio_rank=5, portfolio_size=100
    )
    assert top.tier.value == "P1"
    assert top.basis == "rule"
    assert top.portfolio_rank_required is False
    assert top.portfolio_rank == 5
    assert top.portfolio_size == 100
    assert top.portfolio_percentile == 5.0

    outside = scorer.decide_tier(
        4.0, 4.0, 4.0, score, portfolio_rank=60, portfolio_size=100
    )
    assert outside.tier.value != "P1"
    assert outside.portfolio_rank == 60
    assert outside.portfolio_percentile == 60.0


def test_portfolio_rank_request_validation() -> None:
    base = {"raw_text": "A short request.", "source_channel": "email"}
    bad_pair = client.post(
        "/api/v1/intake/parse",
        json={**base, "portfolio_rank": 3},
    )
    assert bad_pair.status_code == 422
    bad_range = client.post(
        "/api/v1/intake/parse",
        json={**base, "portfolio_rank": 11, "portfolio_size": 10},
    )
    assert bad_range.status_code == 422


def test_confirmed_schema_override(monkeypatch, tmp_path) -> None:
    schema = {
        "type": "object",
        "title": "Confirmed CA Clarity demand schema",
        "properties": {"demand_id": {"type": "string"}},
        "required": ["demand_id"],
    }
    path = tmp_path / "clarity-demand.schema.json"
    path.write_text(json.dumps(schema), encoding="utf-8")

    monkeypatch.setattr(settings, "clarity_schema_source", "clarity")
    monkeypatch.setattr(settings, "clarity_schema_path", path)
    response = client.get("/api/v1/schema/clarity-demand")
    assert response.status_code == 200
    assert response.json()["title"] == "Confirmed CA Clarity demand schema"
    assert response.json()["$schema"] == "https://json-schema.org/draft/2020-12/schema"
    assert client.get("/health").json()["schema_source"] == "clarity"

    monkeypatch.setattr(
        settings, "clarity_schema_path", tmp_path / "missing.schema.json"
    )
    missing = client.get("/api/v1/schema/clarity-demand")
    assert missing.status_code == 500


def test_confirmed_reference_data_marks_items_resolved(
    monkeypatch, tmp_path
) -> None:
    data_dir = Path(__file__).resolve().parents[1] / "app" / "data"
    for name in (
        "strategic_objectives.json",
        "scoring_rubric.json",
        "baseline_metrics.json",
    ):
        document = json.loads((data_dir / name).read_text(encoding="utf-8"))
        document["status"] = "confirmed"
        if name == "strategic_objectives.json":
            document["confirmed_by"] = "pmo@example.com"
        if name == "scoring_rubric.json":
            document["rating_definitions"]["status"] = "confirmed"
            document["midrange_policy"]["status"] = "confirmed"
            document["p1_policy"]["status"] = "confirmed"
        (tmp_path / name).write_text(json.dumps(document), encoding="utf-8")

    schema_path = tmp_path / "schema.json"
    schema_path.write_text(json.dumps({"type": "object"}), encoding="utf-8")
    monkeypatch.setattr(settings, "data_dir", tmp_path)
    monkeypatch.setattr(settings, "clarity_schema_source", "clarity")
    monkeypatch.setattr(settings, "clarity_schema_path", schema_path)
    clear_reference_data_cache()

    try:
        body = client.get("/api/v1/meta/open-items").json()
    finally:
        clear_reference_data_cache()

    assert body["ready"] is True
    assert body["resolved_count"] == body["total_count"]


@pytest.fixture(autouse=True)
def reset_reference_cache():
    yield
    clear_reference_data_cache()
