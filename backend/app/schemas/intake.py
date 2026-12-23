"""Request and response models for the intake endpoints."""

from __future__ import annotations

from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from .clarity import Ratings, ResourceLine, ReviewState
from .common import (
    ExtractionSource,
    OverrideReasonCode,
    RequestType,
    Requester,
    ReviewStatus,
    Tier,
)


class IntakeRequest(BaseModel):
    """A free-text demand request plus optional requester details."""

    model_config = ConfigDict(
        extra="forbid",
        json_schema_extra={
            "examples": [
                {
                    "raw_text": (
                        "Subject: Customer self-service portal\n\n"
                        "From: Dana Whitfield, Customer Operations\n\n"
                        "We need a self-service portal so customers can update their "
                        "details without calling the contact centre. We think it will "
                        "take about two developers and a designer for three months. "
                        "Budget is around USD 120k. Target go-live is Q2 2027. This "
                        "supports our customer experience and efficiency goals."
                    ),
                    "requester": {
                        "name": "Dana Whitfield",
                        "email": "dana.whitfield@example.com",
                        "phone": "+1 555 0100",
                        "business_unit": "Customer Operations",
                    },
                    "source_channel": "email",
                }
            ]
        },
    )

    raw_text: str = Field(
        min_length=1,
        description="Free-text request: pasted email, chat message, form text or notes.",
    )
    requester: Requester | None = Field(
        default=None,
        description="Requester contact details used in the PMO follow-up brief.",
    )
    source_channel: str = Field(
        default="paste",
        description="Where the request came from: email | chat | form | paste.",
    )
    requested_by: str | None = Field(
        default=None, description="Name of the person or team submitting the request."
    )
    portfolio: str | None = Field(
        default=None, description="Optional portfolio hint supplied by the requester."
    )
    currency: str = Field(
        default="USD", min_length=3, max_length=3, description="ISO 4217 currency code."
    )
    portfolio_rank: int | None = Field(
        default=None,
        ge=1,
        description=(
            "Optional 1-based rank of this demand in the portfolio ranking. "
            "Supply together with portfolio_size to apply the P1 rank rule."
        ),
    )
    portfolio_size: int | None = Field(
        default=None,
        ge=1,
        description="Optional total number of scored demands in the portfolio ranking.",
    )

    @model_validator(mode="after")
    def _validate_portfolio_rank(self) -> "IntakeRequest":
        if (self.portfolio_rank is None) != (self.portfolio_size is None):
            raise ValueError(
                "portfolio_rank and portfolio_size must be supplied together"
            )
        if (
            self.portfolio_rank is not None
            and self.portfolio_size is not None
            and self.portfolio_rank > self.portfolio_size
        ):
            raise ValueError("portfolio_rank cannot exceed portfolio_size")
        return self


class FinancialEdit(BaseModel):
    """Analyst corrections to the financial forecast."""

    model_config = ConfigDict(extra="forbid")

    currency: str | None = Field(default=None, min_length=3, max_length=3)
    fiscal_period: str | None = None
    capex: float | None = Field(default=None, ge=0)
    opex: float | None = Field(default=None, ge=0)
    benefit: float | None = Field(default=None, ge=0)


class DemandEdits(BaseModel):
    """Analyst-reviewed extracted values accepted with the tier."""

    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1)
    description: str | None = Field(default=None, min_length=1)
    sponsor: str | None = None
    business_unit: str | None = None
    request_type: RequestType | None = None
    requested_start_date: date | None = None
    requested_end_date: date | None = None
    financial_forecast: FinancialEdit | None = None
    ratings: Ratings | None = None
    resources: list[ResourceLine] | None = None


class ApprovalRequest(BaseModel):
    """PMO analyst confirmation of a payload."""

    model_config = ConfigDict(extra="forbid")

    approved_by: str = Field(min_length=1, description="Analyst name or email.")
    confirmed_tier: Tier | None = Field(
        default=None,
        description="Optional tier override. When omitted the recommended tier stands.",
    )
    confirmed_values: DemandEdits | None = Field(
        default=None,
        description=(
            "Extracted values reviewed by the analyst. Sent together with the "
            "tier so corrections and acceptance are recorded in one action."
        ),
    )
    override_reason_code: OverrideReasonCode | None = Field(
        default=None,
        description=(
            "Required when confirmed_tier differs from the recommended tier; "
            "captured for pilot calibration."
        ),
    )
    waiver_reason: str | None = Field(
        default=None,
        min_length=1,
        description=(
            "Required to accept a payload whose remaining follow-up items are "
            "ambiguous or unconfirmed. Missing required fields can never be waived."
        ),
    )
    notes: str | None = Field(default=None, description="Optional analyst note.")


class ErrorResponse(BaseModel):
    """Standard error envelope."""

    model_config = ConfigDict(extra="forbid")

    detail: str


class IntakeSummary(BaseModel):
    """Compact row for the intake queue."""

    model_config = ConfigDict(extra="forbid")

    demand_id: str
    name: str
    tier: Tier
    priority_score: float
    status: ReviewStatus
    created_at: datetime
    extraction_source: ExtractionSource


class IntakeListResponse(BaseModel):
    """List of generated demands, newest first."""

    model_config = ConfigDict(extra="forbid")

    items: list[IntakeSummary]


class PortfolioRankRequest(BaseModel):
    """Batch ranking request for one or more stored demands."""

    model_config = ConfigDict(extra="forbid")

    demand_ids: list[str] | None = Field(
        default=None,
        description=(
            "Existing demand IDs to rank together. Omit to rank every stored "
            "demand; an empty list is rejected."
        ),
    )
    top_fraction: float | None = Field(
        default=None,
        gt=0,
        le=1,
        description=(
            "Optional override for the P1 top fraction; defaults to "
            "p1_policy.portfolio_rank_top_fraction in the scoring rubric."
        ),
    )

    @field_validator("demand_ids")
    @classmethod
    def _validate_demand_ids(cls, value: list[str] | None) -> list[str] | None:
        if value is None:
            return value
        if not value:
            raise ValueError("demand_ids must contain at least one demand ID")
        if len(set(value)) != len(value):
            raise ValueError("demand_ids must not contain duplicates")
        return value


class PortfolioRankedItem(BaseModel):
    """One demand's place in the portfolio ranking."""

    model_config = ConfigDict(extra="forbid")

    rank: int = Field(ge=1)
    demand_id: str
    name: str
    priority_score: float
    tier: Tier
    basis: str
    portfolio_size: int = Field(ge=1)
    portfolio_percentile: float = Field(ge=0, le=100)


class PortfolioRankResponse(BaseModel):
    """Result of a batch portfolio ranking run."""

    model_config = ConfigDict(extra="forbid")

    portfolio_size: int = Field(ge=1)
    top_fraction: float = Field(gt=0, le=1)
    top_count: int = Field(ge=0)
    tie_break_order: list[str]
    items: list[PortfolioRankedItem]
