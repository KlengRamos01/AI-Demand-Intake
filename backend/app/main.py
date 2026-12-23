"""FastAPI application entry point."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from .api.routes import router
from .config import settings
from .services.confirmation import open_items_status


def create_app() -> FastAPI:
    """Build and configure the FastAPI application."""
    application = FastAPI(
        title=settings.app_name,
        version=settings.app_version,
        description=settings.app_description,
        openapi_url="/openapi.json",
        docs_url="/docs",
        redoc_url="/redoc",
        contact={"name": "Business Process Excellence"},
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=settings.allow_credentials,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.include_router(router, prefix=settings.api_prefix)

    @application.get("/", tags=["ops"], summary="Service banner")
    def root() -> dict:
        return {
            "service": settings.app_name,
            "version": settings.app_version,
            "docs": "/docs",
            "openapi": "/openapi.json",
            "health": "/health",
            "api_prefix": settings.api_prefix,
        }

    @application.get("/health", tags=["ops"], summary="Liveness and configuration probe")
    def health() -> dict:
        open_items = open_items_status()
        return {
            "status": "ok",
            "version": settings.app_version,
            "environment": settings.environment,
            "pipeline_version": settings.pipeline_version,
            "schema_source": settings.clarity_schema_source,
            "open_items_resolved": open_items["resolved_count"],
            "open_items_total": open_items["total_count"],
            "open_items_ready": open_items["ready"],
            "llm_enabled": settings.llm_enabled,
            "llm_configured": settings.llm_configured,
            "llm_provider": "gemini",
            "model": settings.gemini_model,
        }

    return application


app = create_app()
