#!/usr/bin/env python3
"""Check Gemini connectivity for the configured extraction model.

Run from the backend directory:

    .venv/bin/python scripts/check_gemini.py

The check makes one request (no retries) and prints the exact model, endpoint
and Gemini error. It never prints the API key.
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.config import settings  # noqa: E402
from app.services.llm_client import GeminiClient, LLMError  # noqa: E402

SCHEMA = {
    "type": "object",
    "properties": {"ok": {"type": "boolean"}},
    "required": ["ok"],
}


def _mask(key: str | None) -> str:
    if not key:
        return "(not configured)"
    if len(key) <= 10:
        return "*" * len(key)
    return f"{key[:6]}…{key[-4:]}"


async def main() -> int:
    url = f"{settings.gemini_base_url.rstrip('/')}/interactions"
    print(f"endpoint: {url}")
    print(f"model:    {settings.gemini_model}")
    print(f"revision: {settings.gemini_api_revision or '(default)'}")
    print(f"api key:  {_mask(settings.gemini_api_key)}")
    print(f"enabled:  {settings.llm_enabled}")
    print()

    if not settings.gemini_api_key:
        print("GEMINI_API_KEY is blank. Add it to backend/.env.")
        return 2

    # One attempt: this is a diagnostic, not the retrying production path.
    quick = settings.model_copy(update={"gemini_max_retries": 0})
    try:
        completion = await GeminiClient(quick).complete_json(
            "Return ONLY one JSON object. No markdown.",
            'Return exactly {"ok": true}.',
            schema=SCHEMA,
        )
    except LLMError as exc:
        print("FAILED")
        print(str(exc))
        return 1

    print("OK")
    print(f"response model: {completion.model}")
    print(f"latency: {completion.latency_ms} ms")
    print(json.dumps(completion.data, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
