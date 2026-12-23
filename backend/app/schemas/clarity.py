"""Payload models: the Clarity demand record and the plug-in assessment."""

from __future__ import annotations

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .common import (
    AuditEntry,
    ExtractionSource,
    OverrideReasonCode,
    Rating,
    RequestType,
    Requester,
    ReviewStatus,
    Tier,
    TraceabilityEntry,
)


class FollowUpItem(BaseModel):
    """One missing or ambiguous field and the question the PMO should ask."""

    model_config = ConfigDict(extra="forbid")

    field: str = Field(description="Payload field path, e.g. financial_forecast.benefit")
    question: str = Field(description="Question the PMO analyst should ask the requester")
    reason: str | None = Field(default=None, description="Why the field is required")
    requester: Requester | None = None
    contact_available: bool = False
    is_ambiguous: bool = False


class Completeness(BaseModel):
    """Outcome of the Clarity required-field validation."""

    model_config = ConfigDict(extra="forbid")

    is_complete: bool
    missing_fields: list[str] = Field(default_factory=list)
    follow_up_brief: list[FollowUpItem] = Field(default_factory=list)
    flagged_to_analyst: bool = False


class FinancialForecast(BaseModel):
    """Structured, fiscal-period financial forecast."""

    model_config = ConfigDict(extra="forbid")

    currency: str = Field(default="USD", min_length=3, max_length=3)
    fiscal_period: str | None = Field(
        default=None, description="e.g. FY2027-Q1; null when unconfirmed"
    )
    capex: float = Field(default=0.0, ge=0)
    opex: float = Field(default=0.0, ge=0)
    benefit: float | None = Field(default=None, ge=0)
    confidence: float = Field(default=0.0, ge=0, le=1)
    unconfirmed: bool = False


class ResourceLine(BaseModel):
    """A normalised resource ask with role, FTE and duration ranges."""

    model_config = ConfigDict(extra="forbid")

    role: str
    fte_min: float = Field(ge=0)
    fte_max: float = Field(ge=0)
    duration_weeks_min: int = Field(ge=0)
    duration_weeks_max: int = Field(ge=0)
    confidence: float = Field(default=0.0, ge=0, le=1)
    unconfirmed: bool = False

    @model_validator(mode="after")
    def _validate_ranges(self) -> "ResourceLine":
        if self.fte_max < self.fte_min:
            raise ValueError("fte_max must be greater than or equal to fte_min")
        if self.duration_weeks_max < self.duration_weeks_min:
            raise ValueError(
                "duration_weeks_max must be greater than or equal to duration_weeks_min"
            )
        return self


class Ratings(BaseModel):
    """The three 1-5 inputs to the priority score."""

    model_config = ConfigDict(extra="forbid")

    impact: Rating
    urgency: Rating
    effort: Rating


class Triage(BaseModel):
    """The recommended tier, its basis and the required next action."""

    model_config = ConfigDict(extra="forbid")

    tier: Tier
    tier_label: str
    required_action: str
    basis: Literal["rule", "provisional_score_band", "single_request_proxy"]
    analyst_confirmation_required: bool = True
    portfolio_rank_required: bool = False
    portfolio_rank: int | None = Field(default=None, ge=1)
    portfolio_size: int | None = Field(default=None, ge=1)
    portfolio_percentile: float | None = Field(default=None, ge=0, le=100)
    rationale: str | None = None


class StrategicObjectiveMatch(BaseModel):
    """A mapping between the request and a strategic objective."""

    model_config = ConfigDict(extra="forbid")

    id: str
    name: str
    confidence: float = Field(default=0.0, ge=0, le=1)
    rationale: str | None = None


class TierDecision(BaseModel):
    """The recommended and confirmed tier, captured for calibration reporting."""

    model_config = ConfigDict(extra="forbid")

    recommended_tier: Tier
    confirmed_tier: Tier
    overridden: bool = False
    override_reason_code: OverrideReasonCode | None = None
    note: str | None = None
    ratings_corrected: bool = False
    corrected_fields: list[str] = Field(default_factory=list)
    recorded_by: str
    recorded_at: datetime


class ClarityValidationIssue(BaseModel):
    """One field-level result from the Clarity mapping dry run."""

    model_config = ConfigDict(extra="forbid")

    field: str
    code: str
    message: str
    severity: Literal["error", "warning"] = "error"


class ClarityValidationResult(BaseModel):
    """Dry-run result of validating and mapping a payload for Clarity import."""

    model_config = ConfigDict(extra="forbid")

    demand_id: str
    validation_status: Literal["valid", "invalid"]
    ready_for_import: bool
    review_status: ReviewStatus
    mapping_version: str
    mapping_source: str
    schema_source: Literal["mock", "clarity"]
    checked_at: datetime
    mapped_record: dict[str, Any] = Field(default_factory=dict)
    errors: list[ClarityValidationIssue] = Field(default_factory=list)
    warnings: list[ClarityValidationIssue] = Field(default_factory=list)


class ClarityDemand(BaseModel):
    """The demand record the plug-in prepares for CA Clarity.

    The field set is the confirmed v1 contract. Newer target Clarity versions
    can be supplied via ``CLARITY_SCHEMA_PATH``. The assessment fields
    (ratings, triage, completeness, traceability, audit log) are carried
    alongside because the PRD requires them in the payload.
    """

    model_config = ConfigDict(extra="forbid")

    demand_id: str
    name: str
    description: str
    sponsor: str | None = None
    business_unit: str | None = None
    request_type: RequestType
    requested_start_date: date | None = None
    requested_end_date: date | None = None
    status: ReviewStatus = ReviewStatus.PENDING
    priority_score: float = Field(ge=0.4, le=10.0)
    ratings: Ratings
    triage: Triage
    strategic_objectives: list[StrategicObjectiveMatch] = Field(default_factory=list)
    financial_forecast: FinancialForecast
    resources: list[ResourceLine] = Field(default_factory=list)
    completeness: Completeness
    tier_decision: TierDecision | None = None
    traceability: list[TraceabilityEntry] = Field(default_factory=list)
    audit_log: list[AuditEntry] = Field(default_factory=list)


class PayloadMeta(BaseModel):
    """Provenance and processing metadata for a payload."""

    model_config = ConfigDict(extra="forbid")

    demand_id: str
    created_at: datetime
    schema_version: str = "1.0.0"
    schema_source: Literal["mock", "clarity"] = "clarity"
    extraction_source: ExtractionSource
    model: str | None = None
    pipeline_version: str = "1.0.0"
    processing_ms: int | None = None
    warnings: list[str] = Field(default_factory=list)


class ReviewState(BaseModel):
    """The PMO review gate. Nothing is submitted until this is approved."""

    model_config = ConfigDict(extra="forbid")

    status: ReviewStatus = ReviewStatus.PENDING
    required: bool = True
    approved_by: str | None = None
    approved_at: datetime | None = None
    notes: str | None = None
    waiver_applied: bool = False
    waiver_reason: str | None = None


class DemandPayload(BaseModel):
    """The complete response returned by the intake pipeline."""

    model_config = ConfigDict(extra="forbid")

    schema_version: str = "1.0.0"
    meta: PayloadMeta
    clarity_demand: ClarityDemand
    review: ReviewState


class ApprovalResponse(BaseModel):
    """Result of the mock PMO approval action."""

    model_config = ConfigDict(extra="forbid")

    demand_id: str
    review: ReviewState
    waiver_applied: bool = False
    message: str = (
        "Extracted values and tier accepted for Clarity import (mock). "
        "Nothing was submitted."
    )
