"""Gemini client and JSON parsing tests (no network calls)."""

from __future__ import annotations

import json

import httpx
import pytest

from app.config import Settings
from app.services.draft import draft_extraction_schema
from app.services.llm_client import (
    GeminiClient,
    LLMError,
    extract_interaction_text,
    gemini_error_detail,
    gemini_error_hint,
    parse_json_object,
)


def test_parse_plain_json() -> None:
    assert parse_json_object('{"title": "Portal"}') == {"title": "Portal"}


def test_parse_fenced_json() -> None:
    text = '```json\n{"title": "Portal", "resources": []}\n```'
    assert parse_json_object(text)["title"] == "Portal"


def test_parse_json_with_chatter() -> None:
    text = 'Here is the result:\n{"title": "Portal"}\nThanks.'
    assert parse_json_object(text) == {"title": "Portal"}


def test_invalid_json_raises() -> None:
    with pytest.raises(LLMError):
        parse_json_object("not json at all")


def test_non_object_json_raises() -> None:
    with pytest.raises(LLMError):
        parse_json_object("[1, 2, 3]")


def test_extract_interaction_text_from_steps() -> None:
    body = {
        "object": "interaction",
        "model": "gemini-3.5-flash-lite",
        "steps": [
            {"type": "model_output", "content": [{"type": "text", "text": '{"ok": true}'}]}
        ],
    }
    assert extract_interaction_text(body) == '{"ok": true}'


def test_extract_interaction_text_from_output_text() -> None:
    assert extract_interaction_text({"output_text": '{"ok": true}'}) == '{"ok": true}'


def test_extract_interaction_text_from_legacy_candidate() -> None:
    body = {"candidates": [{"content": {"parts": [{"text": "hello"}]}}]}
    assert extract_interaction_text(body) == "hello"


def test_gemini_error_detail_surfaces_google_status_and_reason() -> None:
    response = httpx.Response(
        429,
        json={
            "error": {
                "code": 429,
                "message": "Resource has been exhausted.",
                "status": "RESOURCE_EXHAUSTED",
                "details": [
                    {
                        "@type": "type.googleapis.com/google.rpc.ErrorInfo",
                        "reason": "RATE_LIMIT_EXCEEDED",
                    }
                ],
            }
        },
    )
    detail = gemini_error_detail(response)
    assert "429" in detail
    assert "RESOURCE_EXHAUSTED" in detail
    assert "RATE_LIMIT_EXCEEDED" in detail
    assert "Resource has been exhausted" in detail


def test_gemini_error_detail_handles_plain_text() -> None:
    response = httpx.Response(502, text="upstream unavailable")
    detail = gemini_error_detail(response)
    assert "502" in detail
    assert "upstream unavailable" in detail


def test_gemini_error_hint_points_to_api_key() -> None:
    hint = gemini_error_hint(
        400,
        "gemini-3.5-flash-lite",
        "Gemini API error 400: API key not valid. Please pass a valid API key.",
    )
    assert "GEMINI_API_KEY" in hint
    assert "aistudio.google.com" in hint


def test_gemini_error_hint_points_to_model_config() -> None:
    hint = gemini_error_hint(
        404,
        "gemini-3.5-flash-lite",
        "Gemini API error 404: model not found.",
    )
    assert "GEMINI_MODEL" in hint
    assert "/v1beta" in hint


def test_gemini_error_hint_explains_free_tier_rate_limit() -> None:
    hint = gemini_error_hint(
        429,
        "gemini-3.5-flash-lite",
        "Gemini API error 429: quota exceeded.",
    )
    assert "free tier" in hint
    assert "aistudio.google.com/rate-limit" in hint
    assert "fallback" in hint


def test_default_model_is_free_tier_flash_lite() -> None:
    default = Settings.model_fields["gemini_model"].default
    assert default == "gemini-3.5-flash-lite"


def test_retry_budget_stops_further_delays() -> None:
    client = GeminiClient(Settings(gemini_retry_budget_seconds=1.0))
    assert client._retry_delay_with_budget(0.0, None, 0) is None


def test_structured_output_schema_has_inline_objects() -> None:
    schema = draft_extraction_schema()
    serialised = json.dumps(schema)
    assert "$defs" not in serialised
    assert "$ref" not in serialised
    finance = schema["properties"]["finance"]
    assert finance["type"] == "object"
    assert "currency" in finance["properties"]
