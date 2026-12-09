"""Gemini Interactions API client with JSON parsing and retries."""

from __future__ import annotations

import asyncio
import json
import time
from dataclasses import dataclass
from typing import Any

import httpx

from ..config import Settings


class LLMError(RuntimeError):
    """Raised when the model cannot be reached or does not return JSON."""


def _format_gemini_error(
    error: Any, status: int, fallback_message: str = ""
) -> str:
    """Format a Google API error object or a bare HTTP status."""
    if isinstance(error, dict):
        code = error.get("code") or status
        message = error.get("message") or fallback_message or "Unknown error"
        status_text = error.get("status")
        detail = f"Gemini API error {code}"
        if status_text:
            detail = f"{detail} ({status_text})"
        detail = f"{detail}: {message}"

        reasons: list[str] = []
        details = error.get("details")
        if isinstance(details, list):
            for item in details:
                if isinstance(item, dict):
                    reason = item.get("reason")
                    if reason and str(reason) not in reasons:
                        reasons.append(str(reason))
        if reasons:
            detail = f"{detail} [reason: {', '.join(reasons)}]"
        return detail
    if isinstance(error, str) and error:
        return f"Gemini API error {status}: {error}"
    return f"Gemini API returned HTTP {status}."


def gemini_error_detail(response: httpx.Response) -> str:
    """Return a useful message from a Gemini error response.

    The Gemini API wraps failures in ``{"error": {...}}``. The generic HTTP
    status is not enough to explain a free-tier 429, a model 404 or an invalid
    key, so surface the Google status and reason codes when present.
    """
    fallback = f"Gemini API returned HTTP {response.status_code}."
    try:
        body = response.json()
    except ValueError:
        text = response.text.strip()
        return f"{fallback} {text[:300]}" if text else fallback

    error = body.get("error") if isinstance(body, dict) else body
    return _format_gemini_error(
        error, response.status_code, response.reason_phrase or ""
    )


def gemini_error_hint(status: int, model: str, detail: str) -> str:
    """Add the next action for common Gemini API failures."""
    lowered = detail.lower()
    if (
        status == 401
        or "api key not valid" in lowered
        or "api_key_invalid" in lowered
    ):
        return (
            "Check GEMINI_API_KEY in backend/.env. Create or copy a key at "
            "https://aistudio.google.com/app/apikey, then restart the backend."
        )
    if status == 403:
        if "service_disabled" in lowered or "has not been used" in lowered:
            return (
                "Enable the Generative Language API for the key's Google Cloud "
                "project, or create a key in Google AI Studio, then restart."
            )
        return (
            "The key is valid but not authorised for this request. Check any API "
            "key restrictions and that the Generative Language API is enabled."
        )
    if status == 404:
        return (
            "Check GEMINI_MODEL and GEMINI_BASE_URL. GEMINI_BASE_URL should end "
            "at /v1beta. Free-tier models include gemini-3.5-flash-lite, "
            "gemini-3.8-flash and gemini-4-hydrogen."
        )
    if status == 429:
        return (
            "The Gemini free tier is rate-limited. Wait and retry, or view the "
            "project's RPM/RPD limits in AI Studio "
            "(https://aistudio.google.com/rate-limit). The deterministic "
            "fallback still returns a payload."
        )
    if status == 400 and (
        "thinking_level" in lowered or "thinking level" in lowered
    ):
        return (
            "The selected model may not support GEMINI_THINKING_LEVEL. Set it "
            "to minimal, low, medium or high, or leave it blank and restart."
        )
    if status == 400:
        return (
            "Check that GEMINI_MODEL supports the Interactions API and "
            "structured outputs. The request may also contain an unsupported "
            "schema keyword."
        )
    return ""


@dataclass(slots=True)
class LLMCompletion:
    data: dict[str, Any]
    model: str
    latency_ms: int


def parse_json_object(text: str) -> dict[str, Any]:
    """Parse a JSON object from model output, tolerating fences or chatter."""
    if not isinstance(text, str):
        raise LLMError("Model response did not contain text content.")

    cleaned = text.strip()
    if cleaned.startswith("```"):
        lines = cleaned.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        cleaned = "\n".join(lines).strip()

    try:
        parsed = json.loads(cleaned)
    except json.JSONDecodeError:
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start == -1 or end <= start:
            raise LLMError("Model did not return a JSON object.")
        try:
            parsed = json.loads(cleaned[start : end + 1])
        except json.JSONDecodeError as exc:
            raise LLMError("Model returned malformed JSON.") from exc

    if not isinstance(parsed, dict):
        raise LLMError("Model returned JSON that is not an object.")
    return parsed


def extract_interaction_text(body: dict[str, Any]) -> str:
    """Return the model text from an Interactions API response.

    Raw REST responses use ``steps``; the ``output_text`` convenience property
    exists in the SDKs but is not guaranteed in a raw response. A legacy
    ``generateContent`` body is also accepted so an endpoint override still
    works.
    """
    output_text = body.get("output_text")
    if isinstance(output_text, str) and output_text.strip():
        return output_text

    texts: list[str] = []

    steps = body.get("steps")
    if isinstance(steps, list):
        for step in steps:
            if not isinstance(step, dict) or step.get("type") != "model_output":
                continue
            content = step.get("content")
            if isinstance(content, str):
                texts.append(content)
            elif isinstance(content, list):
                for block in content:
                    if isinstance(block, dict) and block.get("type") == "text":
                        text = block.get("text")
                        if isinstance(text, str) and text.strip():
                            texts.append(text)

    candidates = body.get("candidates")
    if isinstance(candidates, list):
        for candidate in candidates:
            if not isinstance(candidate, dict):
                continue
            content = candidate.get("content")
            if not isinstance(content, dict):
                continue
            parts = content.get("parts")
            if not isinstance(parts, list):
                continue
            for part in parts:
                if isinstance(part, dict):
                    text = part.get("text")
                    if isinstance(text, str) and text.strip():
                        texts.append(text)

    return "\n".join(texts)


class GeminiClient:
    """Small async client for the Gemini Interactions API."""

    RETRYABLE_STATUS = {408, 429, 500, 502, 503, 504}

    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    def _retry_delay(self, response: httpx.Response | None, attempt: int) -> float:
        """Honour Retry-After when supplied, otherwise use a capped backoff."""
        max_delay = max(0.0, self.settings.gemini_retry_max_delay_seconds)
        if response is not None:
            header = response.headers.get("Retry-After")
            if header:
                try:
                    seconds = float(header)
                except ValueError:
                    seconds = 0.0
                if seconds > 0:
                    return min(seconds, max_delay)
        return min(0.6 * (2**attempt), max_delay)

    def _retry_delay_with_budget(
        self,
        deadline: float,
        response: httpx.Response | None,
        attempt: int,
    ) -> float | None:
        """Return a delay, or ``None`` when the retry budget is exhausted."""
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return None
        return min(self._retry_delay(response, attempt), remaining)

    def _payload(
        self, system_prompt: str, user_prompt: str, schema: dict[str, Any] | None
    ) -> dict[str, Any]:
        generation_config: dict[str, Any] = {
            "max_output_tokens": max(1, self.settings.gemini_max_output_tokens),
        }
        thinking_level = (self.settings.gemini_thinking_level or "").strip()
        if thinking_level:
            generation_config["thinking_level"] = thinking_level

        response_format: dict[str, Any] = {
            "type": "text",
            "mime_type": "application/json",
        }
        if schema is not None:
            response_format["schema"] = schema

        return {
            "model": self.settings.gemini_model,
            "system_instruction": system_prompt,
            "input": user_prompt,
            "store": self.settings.gemini_store,
            "generation_config": generation_config,
            "response_format": response_format,
        }

    async def complete_json(
        self,
        system_prompt: str,
        user_prompt: str,
        schema: dict[str, Any] | None = None,
    ) -> LLMCompletion:
        if not self.settings.gemini_api_key:
            raise LLMError("GEMINI_API_KEY is not configured.")

        model = self.settings.gemini_model
        url = f"{self.settings.gemini_base_url.rstrip('/')}/interactions"
        headers = {
            "x-goog-api-key": self.settings.gemini_api_key,
            "Content-Type": "application/json",
        }
        if self.settings.gemini_api_revision:
            headers["Api-Revision"] = self.settings.gemini_api_revision

        payload = self._payload(system_prompt, user_prompt, schema)

        last_error: Exception | None = None
        attempts = max(0, self.settings.gemini_max_retries) + 1
        deadline = time.monotonic() + max(
            0.0, self.settings.gemini_retry_budget_seconds
        )
        timeout = httpx.Timeout(self.settings.gemini_timeout_seconds)

        async with httpx.AsyncClient(timeout=timeout) as client:
            for attempt in range(attempts):
                started = time.perf_counter()
                try:
                    response = await client.post(url, headers=headers, json=payload)
                    try:
                        body = response.json()
                    except ValueError:
                        body = None

                    error = body.get("error") if isinstance(body, dict) else None
                    status = response.status_code
                    code = status
                    if isinstance(error, dict) and isinstance(error.get("code"), int):
                        code = error["code"]

                    if status >= 400 or error is not None:
                        detail = gemini_error_detail(response)
                        detail = f"{detail} [model={model}]"
                        hint = gemini_error_hint(code, model, detail)
                        if hint:
                            detail = f"{detail} {hint}"

                        if code in self.RETRYABLE_STATUS and attempt < attempts - 1:
                            delay = self._retry_delay_with_budget(
                                deadline, response, attempt
                            )
                            if delay is not None:
                                last_error = LLMError(detail)
                                await asyncio.sleep(delay)
                                continue
                        raise LLMError(detail)

                    if not isinstance(body, dict):
                        raise LLMError(
                            f"Gemini API returned a non-JSON body [model={model}]."
                        )

                    text = extract_interaction_text(body)
                    if text.strip():
                        data = parse_json_object(text)
                    elif (
                        "steps" not in body
                        and "object" not in body
                        and "candidates" not in body
                    ):
                        # Structured-output responses may be returned as the
                        # requested object itself rather than an interaction.
                        data = body
                    else:
                        status_text = body.get("status")
                        raise LLMError(
                            "Gemini interaction returned no text content "
                            f"(status={status_text}) [model={model}]."
                        )

                    latency_ms = int((time.perf_counter() - started) * 1000)
                    return LLMCompletion(
                        data=data,
                        model=str(body.get("model") or model),
                        latency_ms=latency_ms,
                    )
                except (httpx.TimeoutException, httpx.TransportError) as exc:
                    last_error = exc
                    if attempt < attempts - 1:
                        delay = self._retry_delay_with_budget(
                            deadline, None, attempt
                        )
                        if delay is not None:
                            await asyncio.sleep(delay)
                            continue
                    break

        failure = str(last_error) if last_error else "unknown error"
        raise LLMError(
            f"Gemini request failed after {attempts} attempt(s): {failure}"
        )
