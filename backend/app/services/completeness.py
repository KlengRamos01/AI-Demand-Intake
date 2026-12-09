"""Clarity required-field validation and the PMO follow-up brief."""

from __future__ import annotations

from ..schemas.clarity import ClarityDemand, Completeness, FollowUpItem
from .normalize import NormalizedExtraction

QUESTIONS: dict[str, tuple[str, str]] = {
    "name": (
        "What is a short, descriptive title for this request?",
        "Clarity needs a demand name.",
    ),
    "sponsor": (
        "Who is the business sponsor accountable for this request?",
        "Clarity requires a sponsor.",
    ),
    "business_unit": (
        "Which business unit owns this request?",
        "Clarity requires a business unit.",
    ),
    "description": (
        "Can you provide a short description of the problem and the requested outcome?",
        "Clarity requires a description.",
    ),
    "requested_start_date": (
        "When would you like the work to start?",
        "Clarity requires a requested start date.",
    ),
    "requested_end_date": (
        "When does the work need to be completed?",
        "Clarity requires a requested end date.",
    ),
    "financial_forecast.amount": (
        "What is the estimated cost and expected benefit, split into CapEx and OpEx where possible?",
        "A financial forecast is required.",
    ),
    "resources": (
        "Which roles and how many FTE are needed, and for how long?",
        "Resource requirements are required.",
    ),
    "resources.confirmed": (
        "Can you confirm the role, FTE and duration for each resource line?",
        "A resource line is marked unconfirmed and must be routed to the reviewer.",
    ),
    "strategic_objectives": (
        "Which strategic objective(s) does this request support?",
        "Strategic alignment is required.",
    ),
    "requester.contact": (
        "The request has no contact details on file. Who should the PMO contact for follow-up?",
        "The PMO needs a name and email or phone to follow up.",
    ),
}


def assess_completeness(extraction: NormalizedExtraction) -> Completeness:
    """Check required fields and build the analyst follow-up brief."""
    missing: list[str] = []
    items: list[FollowUpItem] = []
    contact_available = bool(
        extraction.requester
        and (extraction.requester.email or extraction.requester.phone)
    )

    def add(field: str, ambiguous: bool = False) -> None:
        question, reason = QUESTIONS[field]
        if not ambiguous:
            missing.append(field)
        items.append(
            FollowUpItem(
                field=field,
                question=question,
                reason=reason,
                requester=extraction.requester,
                contact_available=contact_available,
                is_ambiguous=ambiguous,
            )
        )

    if not extraction.title:
        add("name")
    if not extraction.sponsor:
        add("sponsor")
    if not extraction.business_unit:
        add("business_unit")
    if not extraction.description:
        add("description")
    if not extraction.start_date:
        add("requested_start_date")
    if not extraction.end_date:
        add("requested_end_date")

    finance = extraction.finance
    has_amounts = bool(finance.capex or finance.opex or finance.benefit)
    if not has_amounts:
        add("financial_forecast.amount")
    elif finance.unconfirmed:
        add("financial_forecast.amount", ambiguous=True)

    if not extraction.resources:
        add("resources")
    elif any(resource.unconfirmed for resource in extraction.resources):
        add("resources.confirmed", ambiguous=True)

    if not extraction.objectives:
        add("strategic_objectives")

    if not contact_available:
        add("requester.contact", ambiguous=True)

    flagged = bool(items) or finance.unconfirmed or any(
        resource.unconfirmed for resource in extraction.resources
    )
    return Completeness(
        is_complete=not missing,
        missing_fields=missing,
        follow_up_brief=items,
        flagged_to_analyst=flagged,
    )


def reassess_completeness(
    demand: ClarityDemand, previous: Completeness
) -> Completeness:
    """Recheck completeness after the analyst corrects extracted values.

    The original brief is kept for requester-contact context, because the demand
    payload does not store a top-level requester. All demand fields are checked
    again against the edited values.
    """
    contact_item = next(
        (
            item
            for item in previous.follow_up_brief
            if item.field == "requester.contact"
        ),
        None,
    )
    requester = (
        contact_item.requester
        if contact_item is not None
        else next(
            (
                item.requester
                for item in previous.follow_up_brief
                if item.requester is not None
            ),
            None,
        )
    )
    contact_available = (
        contact_item.contact_available
        if contact_item is not None
        else any(item.contact_available for item in previous.follow_up_brief)
    )

    missing: list[str] = []
    items: list[FollowUpItem] = []

    def add(field: str, ambiguous: bool = False) -> None:
        question, reason = QUESTIONS[field]
        if not ambiguous:
            missing.append(field)
        items.append(
            FollowUpItem(
                field=field,
                question=question,
                reason=reason,
                requester=requester,
                contact_available=contact_available,
                is_ambiguous=ambiguous,
            )
        )

    if not demand.name:
        add("name")
    if not demand.sponsor:
        add("sponsor")
    if not demand.business_unit:
        add("business_unit")
    if not demand.description:
        add("description")
    if demand.requested_start_date is None:
        add("requested_start_date")
    if demand.requested_end_date is None:
        add("requested_end_date")

    finance = demand.financial_forecast
    has_amounts = bool(finance.capex or finance.opex or finance.benefit)
    if not has_amounts:
        add("financial_forecast.amount")
    elif finance.unconfirmed:
        add("financial_forecast.amount", ambiguous=True)

    if not demand.resources:
        add("resources")
    elif any(resource.unconfirmed for resource in demand.resources):
        add("resources.confirmed", ambiguous=True)

    if not demand.strategic_objectives:
        add("strategic_objectives")

    if contact_item is not None and not contact_available:
        add("requester.contact", ambiguous=True)

    flagged = bool(items) or finance.unconfirmed or any(
        resource.unconfirmed for resource in demand.resources
    )
    return Completeness(
        is_complete=not missing,
        missing_fields=missing,
        follow_up_brief=items,
        flagged_to_analyst=flagged,
    )
