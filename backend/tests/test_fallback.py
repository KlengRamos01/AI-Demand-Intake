"""Fallback extraction tests against the sample requests."""

from __future__ import annotations

from pathlib import Path

from app.schemas.intake import IntakeRequest
from app.services.fallback import fallback_extract

SAMPLES = Path(__file__).resolve().parents[1] / "samples"


def _request(name: str, requester: dict | None = None) -> IntakeRequest:
    return IntakeRequest(
        raw_text=(SAMPLES / name).read_text(encoding="utf-8"),
        requester=requester,
        source_channel="email",
    )


def test_complete_sample_extraction() -> None:
    request = _request(
        "complete_request.txt",
        {
            "name": "Dana Whitfield",
            "email": "dana.whitfield@example.com",
            "phone": "+1 555 0100",
            "business_unit": "Customer Operations",
        },
    )
    draft = fallback_extract(request)

    assert draft.title == "Customer self-service portal"
    assert draft.sponsor == "Priya Raman, Chief Customer Officer"
    assert draft.business_unit == "Customer Operations"
    assert draft.requested_start_date == "2027-01-01"
    assert draft.requested_end_date == "2027-06-30"
    assert draft.finance.opex == 150000.0
    assert draft.finance.benefit == 450000.0
    assert {"Developer", "Designer", "Business Analyst"} <= {
        resource.role for resource in draft.resources
    }
    durations = {
        resource.role: (resource.duration_weeks_min, resource.duration_weeks_max)
        for resource in draft.resources
    }
    assert durations["Business Analyst"] == (6, 6)
    assert durations["Developer"] == (13, 13)
    assert draft.strategic_objective_ids
    assert 1 <= draft.ratings.impact <= 5
    assert draft.ratings.impact_rationale


def test_incomplete_sample_flags_ambiguity() -> None:
    request = _request(
        "incomplete_request.txt",
        {"name": "Sam", "email": "sam@example.com"},
    )
    draft = fallback_extract(request)

    assert draft.title == "Reporting help"
    assert draft.sponsor is None
    assert draft.business_unit is None
    assert draft.requested_start_date is None
    assert draft.finance.confidence < 0.5
    assert any(resource.unconfirmed for resource in draft.resources)
    assert draft.ratings.effort_rationale


def test_ambiguous_sample_has_no_dates_or_sponsor() -> None:
    draft = fallback_extract(_request("ambiguous_request.txt"))

    assert draft.sponsor is None
    assert draft.requested_start_date is None
    assert draft.requested_end_date is None
    assert draft.resources == []
    assert draft.strategic_objective_ids
