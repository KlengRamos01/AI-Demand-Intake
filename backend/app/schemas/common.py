"""Shared enums and value objects used across the demand-intake pipeline."""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class RequestType(StrEnum):
    """Clarity request type."""

    NEW_CAPABILITY = "new_capability"
    ENHANCEMENT = "enhancement"
    COMPLIANCE = "compliance"
    INFRASTRUCTURE = "infrastructure"
    RESEARCH = "research"
    OTHER = "other"


class Tier(StrEnum):
    """Triage tiers from the process map, with Backlog and Defer split."""

    P1 = "P1"
    P2 = "P2"
    P3 = "P3"
    P4 = "P4"
    DEFER = "DEFER"
    DROP = "DROP"


TIER_LABELS: dict[Tier, str] = {
    Tier.P1: "Critical / Fast-Track",
    Tier.P2: "Quick Wins",
    Tier.P3: "Strategic / Planned",
    Tier.P4: "Backlog",
    Tier.DEFER: "Defer",
    Tier.DROP: "Drop / Reject",
}

TIER_ACTIONS: dict[Tier, str] = {
    Tier.P1: "Start immediately; pause lower-priority work if needed.",
    Tier.P2: "Schedule into the very next sprint or work cycle.",
    Tier.P3: "Add to the formal roadmap; break into smaller phases.",
    Tier.P4: "Place in the backlog; review quarterly.",
    Tier.DEFER: "Defer; revisit when capacity or priorities change.",
    Tier.DROP: "Decline the request and document the rationale.",
}


class ReviewStatus(StrEnum):
    """State of the PMO review gate."""

    PENDING = "pending_pmo_review"
    APPROVED = "approved"
    RETURNED = "returned_for_correction"


class ExtractionSource(StrEnum):
    """Where the structured fields came from."""

    LLM = "llm"
    FALLBACK = "fallback"
    HYBRID = "hybrid"


class OverrideReasonCode(StrEnum):
    """Structured reason for the PMO analyst overriding the recommended tier."""

    MISSING_CONTEXT = "missing_context"
    STRATEGIC_PRIORITY = "strategic_priority"
    CAPACITY_CHANGE = "capacity_change"
    RISK_COMPLIANCE = "risk_compliance"
    DATA_QUALITY = "data_quality"
    OTHER = "other"


class Requester(BaseModel):
    """Requester contact details used in the PMO follow-up brief."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = None
    email: str | None = None
    phone: str | None = None
    business_unit: str | None = None


class Rating(BaseModel):
    """A single 1-5 rating with written rationale."""

    model_config = ConfigDict(extra="forbid")

    value: float = Field(ge=1, le=5, description="1-5 scale; 0.5 increments allowed")
    rationale: str = Field(min_length=1, description="Why this rating was given")


class TraceabilityEntry(BaseModel):
    """Links a payload field back to the source text."""

    model_config = ConfigDict(extra="forbid")

    field: str
    source_snippet: str
    start: int | None = None
    end: int | None = None
    method: Literal["llm", "fallback", "normalized", "default"] = "fallback"
    confidence: float = Field(default=0.0, ge=0, le=1)


class AuditEntry(BaseModel):
    """One immutable entry in the payload audit log."""

    model_config = ConfigDict(extra="forbid")

    timestamp: datetime
    actor: str
    action: str
    notes: str | None = None
