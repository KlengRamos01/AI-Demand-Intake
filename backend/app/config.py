"""Application configuration.

Values are read from environment variables (and an optional local ``.env``
file). The backend is designed to run without any external credentials: when
``GEMINI_API_KEY`` is missing the LLM layer falls back to a deterministic
parser so the API still returns a valid, clearly-labelled payload.
"""

from __future__ import annotations

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

PACKAGE_DIR = Path(__file__).resolve().parent
DATA_DIR = PACKAGE_DIR / "data"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    app_name: str = "AI Demand Intake Plug-in for CA Clarity"
    app_version: str = "1.0.0"
    app_description: str = (
        "Reference implementation of the AI Demand Intake plug-in. It turns a "
        "natural-language request into a validated, scored, Clarity-ready demand "
        "payload with source traceability, an audit log and a PMO review gate. "
        "The CA Clarity demand schema is a documented mock pending confirmation "
        "of the target Clarity version and demand object."
    )
    api_prefix: str = "/api/v1"
    environment: str = "local"
    cors_origins: list[str] = ["*"]
    allow_credentials: bool = False
    pipeline_version: str = "1.0.0"

    # Gemini Developer API (Google AI Studio free tier). Leave the key blank
    # to run offline. Gemini 3.5 Flash-Lite is free-tier, supports structured
    # outputs and is optimised for high-volume extraction.
    gemini_api_key: str | None = None
    gemini_base_url: str = "https://generativelanguage.googleapis.com/v1beta"
    gemini_model: str = "gemini-3.5-flash-lite"
    gemini_api_revision: str = "2026-05-20"
    gemini_timeout_seconds: float = 90.0
    gemini_max_retries: int = 4
    gemini_retry_max_delay_seconds: float = 15.0
    gemini_retry_budget_seconds: float = 30.0
    gemini_max_output_tokens: int = 8192
    gemini_thinking_level: str = "minimal"
    gemini_store: bool = False
    llm_enabled: bool = True

    data_dir: Path = DATA_DIR

    @property
    def llm_configured(self) -> bool:
        """True only when the LLM layer is enabled *and* a key is present."""
        return self.llm_enabled and bool(self.gemini_api_key)


settings = Settings()
