"""Date, duration and fiscal-period parsing for the fallback extractor."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import date, timedelta

MONTHS: dict[str, int] = {
    "january": 1, "jan": 1,
    "february": 2, "feb": 2,
    "march": 3, "mar": 3,
    "april": 4, "apr": 4,
    "may": 5,
    "june": 6, "jun": 6,
    "july": 7, "jul": 7,
    "august": 8, "aug": 8,
    "september": 9, "sep": 9, "sept": 9,
    "october": 10, "oct": 10,
    "november": 11, "nov": 11,
    "december": 12, "dec": 12,
}

QUARTERS: dict[int, tuple[int, int, int, int]] = {
    1: (1, 1, 3, 31),
    2: (4, 1, 6, 30),
    3: (7, 1, 9, 30),
    4: (10, 1, 12, 31),
}

WORD_NUMBERS: dict[str, float] = {
    "a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4,
    "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "a few": 3, "few": 3, "several": 4, "a couple": 2, "couple": 2,
}

UNIT_WEEKS: dict[str, float] = {
    "week": 1, "weeks": 1, "wk": 1, "wks": 1,
    "month": 4.345, "months": 4.345,
    "year": 52, "years": 52,
}

MONTH_PATTERN = (
    r"(January|February|March|April|May|June|July|August|September|October|"
    r"November|December|Jan|Feb|Mar|Apr|Jun|Jul|Aug|Sep|Sept|Oct|Nov|Dec)"
)

START_WORDS = (
    "start", "begin", "kick off", "kickoff", "from", "commence", "launch",
)
END_WORDS = (
    "end", "complete", "finish", "go-live", "go live", "target", "by",
    "before", "due", "deliver",
)


@dataclass(frozen=True)
class DateToken:
    start: date
    end: date
    pos: int
    raw: str
    kind: str


@dataclass(frozen=True)
class DateRange:
    start: date | None
    end: date | None
    duration_weeks: tuple[int, int] | None = None


def _last_day(year: int, month: int) -> int:
    if month == 12:
        return 31
    return (date(year, month + 1, 1) - timedelta(days=1)).day


def find_date_tokens(text: str) -> list[DateToken]:
    """Find ISO dates, ``Month YYYY`` and ``Qn YYYY`` tokens."""
    tokens: list[DateToken] = []

    for match in re.finditer(r"\b(20\d{2})-(\d{1,2})-(\d{1,2})\b", text):
        try:
            value = date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
        except ValueError:
            continue
        tokens.append(DateToken(value, value, match.start(), match.group(0), "iso"))

    for match in re.finditer(rf"\b(\d{{1,2}})\s+{MONTH_PATTERN}\s+(20\d{{2}})\b", text, re.I):
        month = MONTHS[match.group(2).lower()]
        try:
            value = date(int(match.group(3)), month, int(match.group(1)))
        except ValueError:
            continue
        tokens.append(DateToken(value, value, match.start(), match.group(0), "iso"))

    for match in re.finditer(rf"\b{MONTH_PATTERN}\s+(\d{{1,2}}),?\s+(20\d{{2}})\b", text, re.I):
        month = MONTHS[match.group(1).lower()]
        try:
            value = date(int(match.group(3)), month, int(match.group(2)))
        except ValueError:
            continue
        tokens.append(DateToken(value, value, match.start(), match.group(0), "iso"))

    for match in re.finditer(rf"\b{MONTH_PATTERN}\s+(20\d{{2}})\b", text, re.I):
        month = MONTHS[match.group(1).lower()]
        year = int(match.group(2))
        tokens.append(
            DateToken(
                date(year, month, 1),
                date(year, month, _last_day(year, month)),
                match.start(),
                match.group(0),
                "month",
            )
        )

    for match in re.finditer(r"\bQ([1-4])\s*(?:of\s*)?(20\d{2})\b", text, re.I):
        quarter = int(match.group(1))
        year = int(match.group(2))
        start_month, start_day, end_month, end_day = QUARTERS[quarter]
        tokens.append(
            DateToken(
                date(year, start_month, start_day),
                date(year, end_month, end_day),
                match.start(),
                match.group(0),
                "quarter",
            )
        )

    for match in re.finditer(r"\b(20\d{2})-Q([1-4])\b", text, re.I):
        year = int(match.group(1))
        quarter = int(match.group(2))
        start_month, start_day, end_month, end_day = QUARTERS[quarter]
        tokens.append(
            DateToken(
                date(year, start_month, start_day),
                date(year, end_month, end_day),
                match.start(),
                match.group(0),
                "quarter",
            )
        )

    # De-duplicate tokens that start at the same position.
    seen: set[int] = set()
    unique: list[DateToken] = []
    for token in sorted(tokens, key=lambda item: item.pos):
        if token.pos in seen:
            continue
        seen.add(token.pos)
        unique.append(token)
    return unique


def _to_weeks(quantity: float, unit: str) -> int:
    return max(1, round(quantity * UNIT_WEEKS[unit.lower()]))


def find_duration(text: str) -> tuple[int, int] | None:
    """Return a ``(min_weeks, max_weeks)`` duration if one is stated."""
    range_match = re.search(
        r"(?P<a>\d+(?:\.\d+)?)\s*(?:-|–|to)\s*(?P<b>\d+(?:\.\d+)?)\s*"
        r"(?P<unit>weeks?|wks?|months?|years?)",
        text,
        re.I,
    )
    if range_match:
        unit = range_match.group("unit")
        low = _to_weeks(float(range_match.group("a")), unit)
        high = _to_weeks(float(range_match.group("b")), unit)
        return (min(low, high), max(low, high))

    single = re.search(
        r"(?P<qty>\d+(?:\.\d+)?|a\s+few|few|several|a\s+couple|couple|an?|one|two|"
        r"three|four|five|six|seven|eight|nine|ten)\s*"
        r"(?P<unit>weeks?|wks?|months?|years?)",
        text,
        re.I,
    )
    if not single:
        return None
    raw = re.sub(r"\s+", " ", single.group("qty").lower())
    quantity = WORD_NUMBERS.get(raw)
    if quantity is None:
        try:
            quantity = float(raw)
        except ValueError:
            return None
    weeks = _to_weeks(quantity, single.group("unit"))
    return (weeks, weeks)


def _context(text: str, position: int, width: int = 60) -> str:
    return text[max(0, position - width) : position].lower()


def _mentions(context: str, words: tuple[str, ...]) -> bool:
    return any(word in context for word in words)


def parse_date_range(text: str) -> DateRange:
    """Extract a requested start and end date plus any stated duration."""
    tokens = find_date_tokens(text)
    duration = find_duration(text)

    if not tokens:
        return DateRange(None, None, duration)

    if len(tokens) == 1:
        token = tokens[0]
        context = _context(text, token.pos)
        if _mentions(context, START_WORDS):
            start = token.start
            end = (
                start + timedelta(weeks=duration[1]) if duration else None
            )
        elif _mentions(context, END_WORDS):
            end = token.end
            start = (
                end - timedelta(weeks=duration[1]) if duration else None
            )
        else:
            end = token.end
            start = (
                end - timedelta(weeks=duration[1]) if duration else None
            )
        return DateRange(start, end, duration)

    first, second = tokens[0], tokens[1]
    first_context = _context(text, first.pos)
    second_context = _context(text, second.pos)

    if _mentions(first_context, END_WORDS) and _mentions(second_context, START_WORDS):
        start, end = second.start, first.end
    else:
        start, end = first.start, second.end

    if start > end:
        start, end = end, start
    return DateRange(start, end, duration)


def fiscal_period_for(value: date | None) -> str | None:
    """Return a calendar fiscal period such as ``FY2027-Q2``."""
    if value is None:
        return None
    quarter = (value.month - 1) // 3 + 1
    return f"FY{value.year}-Q{quarter}"
