"""Cached access to reference data files."""

from __future__ import annotations

import json
from functools import lru_cache
from typing import Any

from ..config import settings


@lru_cache(maxsize=1)
def strategic_objectives() -> tuple[dict[str, Any], ...]:
    """Return the configured strategic objectives as an immutable tuple."""
    path = settings.data_dir / "strategic_objectives.json"
    data = json.loads(path.read_text(encoding="utf-8"))
    return tuple(data["objectives"])


@lru_cache(maxsize=1)
def scoring_rubric() -> dict[str, Any]:
    """Return the scoring rubric document."""
    path = settings.data_dir / "scoring_rubric.json"
    return json.loads(path.read_text(encoding="utf-8"))
