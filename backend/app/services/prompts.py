"""Prompt construction for the Gemini extraction step."""

from __future__ import annotations

from ..schemas.intake import IntakeRequest
from .reference_data import scoring_rubric

DEFAULT_FIELD_NOTES = {
    "Impact (1-5)": "strategic alignment and financial value",
    "Urgency (1-5)": "requested start and end dates and any stated risk",
    "Effort (1-5)": "roles, FTE and duration; higher effort lowers the score",
}


def _rating_guidance() -> str:
    """Build the scoring guidance from the configurable rubric."""
    definitions = scoring_rubric().get("rating_definitions", {}).get("scales", {})
    labels = {
        "impact": "Impact (1-5)",
        "urgency": "Urgency (1-5)",
        "effort": "Effort (1-5)",
    }
    lines: list[str] = []
    for key, label in labels.items():
        levels = definitions.get(key)
        if isinstance(levels, dict) and levels:
            ordered = "; ".join(
                f"{value}={text}" for value, text in sorted(
                    levels.items(), key=lambda item: int(item[0])
                )
            )
            lines.append(f"- {label}: {ordered}.")
        else:
            lines.append(f"- {label}: {DEFAULT_FIELD_NOTES[label]}.")
    return "\n".join(lines)


SYSTEM_PROMPT = """You are the parsing and scoring engine for an AI demand intake plug-in for CA Clarity.
You convert one free-text demand request into a single strict JSON object.

Rules:
- Return ONLY the JSON object. No markdown, no code fences, no commentary.
- Never invent facts. Use null when a value is not stated.
- Normalise dates to ISO 8601 (YYYY-MM-DD). If only a quarter is given, use the quarter's last day for the end date.
- Normalise money to numbers in the stated currency.
- Rate impact, urgency and effort on a 1-5 scale and give a short written rationale for each.
- Map the request to at most three strategic objective IDs from the supplied list.
- If a field is vague or missing, add a short note to "ambiguities".
"""


def build_user_prompt(request: IntakeRequest, objectives: tuple[dict, ...]) -> str:
    requester = request.requester
    obj_lines = "\n".join(
        f"- {objective['id']}: {objective['name']} - {objective['description']}"
        for objective in objectives
    )
    return f"""REQUEST TEXT
\"\"\"
{request.raw_text}
\"\"\"

REQUESTER (supplied, may be incomplete)
name: {requester.name if requester else None}
email: {requester.email if requester else None}
phone: {requester.phone if requester else None}
business unit: {requester.business_unit if requester else None}
currency: {request.currency}

STRATEGIC OBJECTIVES
{obj_lines}

SCORING RUBRIC
{_rating_guidance()}
- High = 4.5 to 5. Low = 1 to less than 2.
- The server computes the priority score as (impact + urgency) / effort. Do not compute it.

RETURN EXACTLY THIS JSON SHAPE
{{
  "title": null,
  "sponsor": null,
  "business_unit": null,
  "description": null,
  "request_type": "new_capability|enhancement|compliance|infrastructure|research|other",
  "requested_start_date": null,
  "requested_end_date": null,
  "requester_name": null,
  "requester_email": null,
  "requester_phone": null,
  "finance": {{
    "currency": "USD",
    "capex": 0,
    "opex": 0,
    "benefit": null,
    "fiscal_period": null,
    "confidence": 0.0,
    "source_snippet": null
  }},
  "resources": [
    {{
      "role": null,
      "fte_min": 0,
      "fte_max": 0,
      "duration_weeks_min": 0,
      "duration_weeks_max": 0,
      "confidence": 0.0,
      "unconfirmed": true,
      "source_snippet": null
    }}
  ],
  "strategic_objective_ids": [],
  "ratings": {{
    "impact": null,
    "impact_rationale": null,
    "urgency": null,
    "urgency_rationale": null,
    "effort": null,
    "effort_rationale": null
  }},
  "ambiguities": [],
  "field_confidence": {{}},
  "evidence": {{}},
  "request_type_rationale": null
}}
"""
