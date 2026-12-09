"""Completeness validation and PMO follow-up brief tests."""

from __future__ import annotations

from pathlib import Path

from app.schemas.common import ExtractionSource
from app.schemas.intake import IntakeRequest
from app.services.completeness import assess_completeness
from app.services.fallback import fallback_extract
from app.services.normalize import normalize

SAMPLES = Path(__file__).resolve().parents[1] / "samples"


def _assess(name: str, requester: dict | None = None):
    request = IntakeRequest(
        raw_text=(SAMPLES / name).read_text(encoding="utf-8"),
        requester=requester,
        source_channel="email",
    )
    draft = fallback_extract(request)
    normalized = normalize(
        draft, request, ExtractionSource.FALLBACK, None, []
    )
    return normalized, assess_completeness(normalized)


def test_complete_request_is_complete() -> None:
    _, completeness = _assess(
        "complete_request.txt",
        {
            "name": "Dana Whitfield",
            "email": "dana.whitfield@example.com",
            "phone": "+1 555 0100",
            "business_unit": "Customer Operations",
        },
    )
    assert completeness.is_complete is True
    assert completeness.missing_fields == []
    assert completeness.follow_up_brief == []
    assert completeness.flagged_to_analyst is False


def test_incomplete_request_has_brief() -> None:
    _, completeness = _assess(
        "incomplete_request.txt",
        {"name": "Sam", "email": "sam@example.com"},
    )
    assert completeness.is_complete is False
    assert completeness.flagged_to_analyst is True
    assert "sponsor" in completeness.missing_fields
    assert "business_unit" in completeness.missing_fields
    assert "financial_forecast.amount" in completeness.missing_fields
    assert completeness.follow_up_brief
    assert all(item.question for item in completeness.follow_up_brief)
    assert all(item.contact_available for item in completeness.follow_up_brief)


def test_missing_contact_is_flagged_to_analyst() -> None:
    _, completeness = _assess("ambiguous_request.txt")
    contact_items = [
        item
        for item in completeness.follow_up_brief
        if item.field == "requester.contact"
    ]
    assert contact_items
    assert contact_items[0].is_ambiguous is True
    assert completeness.flagged_to_analyst is True
