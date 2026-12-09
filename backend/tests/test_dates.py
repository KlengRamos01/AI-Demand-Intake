"""Date and duration parsing tests."""

from __future__ import annotations

from datetime import date

from app.services.dates import (
    find_duration,
    fiscal_period_for,
    parse_date_range,
)


def test_quarter_start_and_target_end() -> None:
    result = parse_date_range(
        "Requested start: Q1 2027. Target go-live: Q2 2027."
    )
    assert result.start == date(2027, 1, 1)
    assert result.end == date(2027, 6, 30)


def test_single_quarter_with_start_context() -> None:
    result = parse_date_range("We want to start Q1 2027.")
    assert result.start == date(2027, 1, 1)
    assert result.end is None


def test_single_quarter_with_end_context() -> None:
    result = parse_date_range("Target go-live: Q2 2027.")
    assert result.start is None
    assert result.end == date(2027, 6, 30)


def test_duration_in_weeks_and_months() -> None:
    assert find_duration("three months") == (13, 13)
    assert find_duration("3-6 months") == (13, 26)
    assert find_duration("for six weeks") == (6, 6)


def test_duration_is_used_to_derive_end_date() -> None:
    result = parse_date_range("Start Q1 2027 for three months.")
    assert result.start == date(2027, 1, 1)
    assert result.end is not None
    assert result.end > result.start


def test_fiscal_period() -> None:
    assert fiscal_period_for(date(2027, 5, 1)) == "FY2027-Q2"
    assert fiscal_period_for(None) is None
