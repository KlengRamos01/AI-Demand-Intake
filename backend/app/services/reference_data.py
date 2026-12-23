"""Cached access to reference data files.

All business reference data lives in JSON under ``settings.data_dir`` so the
open PRD items (strategic objectives, rating definitions, baseline metrics,
tier policies) can be confirmed without touching code. Each file carries a
``status`` field: ``placeholder``/``provisional`` until the business signs it
off, then ``confirmed``.
"""

from __future__ import annotations

import json
from functools import lru_cache
from typing import Any

from ..config import settings


def _read_data(filename: str) -> dict[str, Any]:
    path = settings.data_dir / filename
    if not path.exists():
        raise FileNotFoundError(f"Reference data file '{path}' is missing.")
    return json.loads(path.read_text(encoding="utf-8"))


def clear_reference_data_cache() -> None:
    """Clear cached files (used by tests after changing ``settings.data_dir``)."""
    strategic_objectives.cache_clear()
    strategic_objectives_document.cache_clear()
    scoring_rubric.cache_clear()
    baseline_metrics.cache_clear()
    clarity_field_mapping.cache_clear()


@lru_cache(maxsize=1)
def strategic_objectives_document() -> dict[str, Any]:
    """Return the full strategic objectives document with its status metadata."""
    return _read_data("strategic_objectives.json")


@lru_cache(maxsize=1)
def strategic_objectives() -> tuple[dict[str, Any], ...]:
    """Return the configured strategic objectives as an immutable tuple."""
    return tuple(strategic_objectives_document()["objectives"])


@lru_cache(maxsize=1)
def scoring_rubric() -> dict[str, Any]:
    """Return the scoring rubric document."""
    return _read_data("scoring_rubric.json")


@lru_cache(maxsize=1)
def baseline_metrics() -> dict[str, Any]:
    """Return the success-metric baseline document."""
    return _read_data("baseline_metrics.json")


@lru_cache(maxsize=1)
def clarity_field_mapping() -> dict[str, Any]:
    """Return the Clarity field mapping, lookups and target formats."""
    return _read_data("clarity_field_mapping.json")


def midrange_policy() -> dict[str, Any]:
    """Return the data-driven mid-range tier policy."""
    return scoring_rubric().get("midrange_policy", {})


def p1_policy() -> dict[str, Any]:
    """Return the data-driven P1 policy."""
    return scoring_rubric().get("p1_policy", {})
