# AI Demand Intake — Backend (v1)

FastAPI reference backend for the **AI Demand Intake plug-in for CA Clarity**.
It accepts a natural-language request and returns a validated, scored,
Clarity-ready demand payload with source traceability, an audit log and a PMO
review gate.

> **Status:** backend, standalone web component (including consolidated
> clarifications and the P1–Drop tier guide), Next.js demo and OpenCode working
> journal complete (Phases 1–5).

## Pipeline

`POST /api/v1/intake/parse` runs the eight-step triage flow:

1. **Extract** metadata from free text. The LLM is Gemini
   `gemini-3.5-flash-lite` on the free tier; a deterministic parser fills any
   gaps and runs alone when no key is configured.
2. **Validate** required Clarity fields and build the PMO follow-up brief
   (missing field, question, requester contact).
3. **Normalise** costs into a fiscal-period CapEx/OpEx forecast with currency.
4. **Normalise** resource asks into role, FTE and duration ranges, flagging
   `unconfirmed` lines.
5. **Score** impact, urgency and effort (1–5 with rationale) and compute
   `(impact + urgency) / effort` on the server.
6. **Recommend a tier** (P1, P2, P3, P4 Backlog, Defer or Drop) with the required action.
7. **Build the payload** with source traceability and an audit log.
8. **Hold at the review gate.** Nothing is submitted to Clarity.

## Requirements

- Python 3.11+ (developed on 3.12)
- [`uv`](https://docs.astral.sh/uv/) (recommended) or `pip`

## Install

```bash
cd backend
uv venv --python 3.12
uv pip install -r requirements.txt
```

Or with plain pip:

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

## Configure

```bash
cp .env.example .env
# Add GEMINI_API_KEY, or leave it blank to run in offline fallback mode.
```

The default model is `gemini-3.5-flash-lite` on the free
[Gemini Developer API](https://ai.google.dev/gemini-api/docs/pricing) tier. It
supports structured outputs and is optimised for extraction. Other free-tier
options include `gemini-3.8-flash` and `gemini-4-hydrogen`; override
`GEMINI_MODEL` to switch. Free-tier limits are enforced per project and can
change, so two errors are common:

| Error | Meaning | Fix |
|---|---|---|
| `429 RESOURCE_EXHAUSTED` | The project has hit its free-tier RPM/RPD limit. | Wait for the window to reset, or check the active limits in [AI Studio](https://aistudio.google.com/rate-limit). The deterministic fallback still returns a payload. |
| `400 API key not valid` | The key is missing, revoked or from the wrong project. | Create a key at <https://aistudio.google.com/app/apikey>, paste it into `GEMINI_API_KEY`, then restart the backend. |
| `403 SERVICE_DISABLED` | The Generative Language API is disabled for the key's project. | Enable it in Google Cloud, or create an AI Studio key and restart. |
| `404 model not found` | The model ID or API base is wrong. | Check `GEMINI_MODEL` and ensure `GEMINI_BASE_URL` ends at `/v1beta`. |

The client uses the recommended Gemini Interactions API and asks for a JSON
schema. It retries `429`/`5xx` responses with capped backoff, honours the
`Retry-After` header and stops at a configurable retry budget. If the LLM still
fails, the payload warning includes the exact Gemini message while the
deterministic fallback keeps the API working.

Run the connectivity check to see the exact request, model and error without
starting the API:

```bash
cd backend
.venv/bin/python scripts/check_gemini.py
```

| Variable | Default | Purpose |
|---|---|---|
| `GEMINI_API_KEY` | _(blank)_ | Gemini API key. Blank = deterministic fallback parser. |
| `GEMINI_BASE_URL` | `https://generativelanguage.googleapis.com/v1beta` | Gemini API base. |
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` | Extraction/scoring model. |
| `GEMINI_API_REVISION` | `2026-05-20` | Interactions API revision header. |
| `GEMINI_TIMEOUT_SECONDS` | `90` | Per-request timeout. |
| `GEMINI_MAX_RETRIES` | `4` | Retries on transient failures. |
| `GEMINI_RETRY_MAX_DELAY_SECONDS` | `15` | Upper bound for Retry-After/backoff. |
| `GEMINI_RETRY_BUDGET_SECONDS` | `30` | Total time allowed for retries. |
| `GEMINI_MAX_OUTPUT_TOKENS` | `8192` | Output cap, including thinking tokens. |
| `GEMINI_THINKING_LEVEL` | `minimal` | `minimal`, `low`, `medium` or `high`; blank to omit. |
| `GEMINI_STORE` | `false` | Keep Gemini interactions server-side. `false` opts out. |
| `LLM_ENABLED` | `true` | Set `false` to force the offline parser. |
| `ENVIRONMENT` | `local` | Reported by `/health`. |
| `API_PREFIX` | `/api/v1` | Route prefix. |
| `CLARITY_SCHEMA_SOURCE` | `clarity` | `clarity` serves the confirmed schema; `mock` uses the generated development mock. |
| `CLARITY_SCHEMA_PATH` | `app/data/clarity_demand_schema.confirmed.json` | Path to the Clarity demand JSON Schema (absolute, or relative to `backend/`); used when source is `clarity`. |

## PRD open items (confirmed)

All open PRD items are confirmed for v1. Check the status with:

```bash
curl -s http://localhost:8000/api/v1/meta/open-items | python -m json.tool
```

- **Clarity schema:** the confirmed v1 schema is
  `app/data/clarity_demand_schema.confirmed.json`; payloads report
  `meta.schema_source: "clarity"`. Set `CLARITY_SCHEMA_SOURCE=mock` for the
  generated development mock, or point `CLARITY_SCHEMA_PATH` at a newer schema.
- **Reference data:** `strategic_objectives.json`, `scoring_rubric.json` and
  `baseline_metrics.json` carry `status: "confirmed"`, `confirmed_by` and
  `confirmed_at`. Mid-range and P1 results now use `basis: "rule"`.
- **P1 ranking:** pass `portfolio_rank` and `portfolio_size` on a parse request
  to apply the portfolio rank rule; otherwise the confirmed score rule applies.
- **Baselines:** numeric baselines are recorded at pilot start per the PRD; the
  measurement plan is confirmed in `baseline_metrics.json`.

## Run

```bash
cd backend
.venv/bin/uvicorn app.main:app --reload --port 8000
```

- API docs: <http://localhost:8000/docs>
- OpenAPI: <http://localhost:8000/openapi.json>
- Health: <http://localhost:8000/health>

## Endpoints

| Method | Path | Purpose |
|---|---|---|
| `GET` | `/health` | Liveness and configuration probe. |
| `POST` | `/api/v1/intake/parse` | Full pipeline; returns the payload. |
| `GET` | `/api/v1/intake` | List generated payloads (newest first). |
| `GET` | `/api/v1/intake/{demand_id}` | Retrieve a payload. |
| `POST` | `/api/v1/intake/{demand_id}/approve` | Mock PMO acceptance of reviewed values + optional tier override; enforces completeness gate and waiver rules. |
| `POST` | `/api/v1/intake/portfolio-rank` | Batch-rank stored demands and apply the top-fraction P1 rule. |
| `POST` | `/api/v1/intake/{demand_id}/clarity-validation` | Dry-run validate the payload against the Clarity field mapping; returns mapped record + errors/warnings. |
| `GET` | `/api/v1/strategic-objectives` | Strategic objectives used for mapping with their confirmation status. |
| `GET` | `/api/v1/schema/clarity-demand` | Active Clarity demand JSON Schema (confirmed v1 by default). |
| `GET` | `/api/v1/meta/scoring-rubric` | Score formula, scales, rating definitions, tier rules, mid-range policy and P1 policy. |
| `GET` | `/api/v1/meta/clarity-mapping` | Clarity field names/IDs, lookup codes, resource mapping and format rules. |
| `GET` | `/api/v1/meta/calibration-report` | Reviewed-tier count, match rate, override reason counts and tier disagreements. |
| `GET` | `/api/v1/meta/baseline-metrics` | Success-metric baselines and pilot plan with confirmation status. |
| `GET` | `/api/v1/meta/open-items` | Confirmation status of the open PRD items and how each is configured. |
| `GET` | `/openapi.json` | OpenAPI 3.1 contract. |

## Example

```bash
curl -s http://localhost:8000/api/v1/intake/parse \
  -H "Content-Type: application/json" \
  -d '{
    "raw_text": "Subject: Customer self-service portal\n\nFrom: Dana Whitfield, Customer Operations\nSponsor: Priya Raman, Chief Customer Officer\nBusiness unit: Customer Operations\n\nWe need a self-service portal so customers can update their details without calling the contact centre.\n\nRequested start: Q1 2027. Target go-live: Q2 2027.\nBudget: USD 120k opex. Expected benefit: USD 450k per year.\nResources: two developers and one designer for three months.\nRisk: contact-centre capacity is rising.",
    "source_channel": "email",
    "requester": {
      "name": "Dana Whitfield",
      "email": "dana.whitfield@example.com",
      "phone": "+1 555 0100",
      "business_unit": "Customer Operations"
    }
  }' | python -m json.tool
```

Sample payloads are in [`samples/`](samples/). Each sample file can be loaded
into the `raw_text` field; see [`samples/README.md`](samples/README.md).

## Payload shape

```json
{
  "schema_version": "1.0.0",
  "meta": {
    "demand_id": "DEM-2026-0001",
    "created_at": "...",
    "schema_source": "clarity",
    "extraction_source": "llm | hybrid | fallback",
    "model": "gemini-3.5-flash-lite",
    "warnings": []
  },
  "clarity_demand": {
    "name": "...",
    "description": "...",
    "sponsor": "...",
    "business_unit": "...",
    "request_type": "new_capability",
    "requested_start_date": "2027-01-01",
    "requested_end_date": "2027-06-30",
    "status": "pending_pmo_review",
    "priority_score": 2.25,
    "ratings": {
      "impact": { "value": 5.0, "rationale": "..." },
      "urgency": { "value": 4.0, "rationale": "..." },
      "effort": { "value": 4.0, "rationale": "..." }
    },
    "triage": {
      "tier": "P4",
      "tier_label": "Backlog",
      "required_action": "...",
      "basis": "rule | provisional_score_band | single_request_proxy",
      "analyst_confirmation_required": true,
      "portfolio_rank_required": false
    },
    "strategic_objectives": [],
    "financial_forecast": {},
    "resources": [],
    "completeness": {
      "is_complete": false,
      "missing_fields": [],
      "follow_up_brief": [
        {
          "field": "sponsor",
          "question": "Who is the business sponsor accountable for this request?",
          "reason": "Clarity requires a sponsor.",
          "requester": { "name": "...", "email": "...", "phone": "...", "business_unit": "..." },
          "contact_available": true,
          "is_ambiguous": false
        }
      ],
      "flagged_to_analyst": true
    },
    "tier_decision": null,
    "traceability": [],
    "audit_log": []
  },
  "review": {
    "status": "pending_pmo_review",
    "required": true,
    "approved_by": null,
    "approved_at": null,
    "notes": null,
    "waiver_applied": false,
    "waiver_reason": null
  }
}
```

## Scoring and tiers

The score is `(impact + urgency) / effort`, bounded to 0.4–10.0 and recomputed
server-side. High = 4.5–5; low = 1 to less than 2. The tier rules are driven by
`app/data/scoring_rubric.json` so business confirmation does not require code
changes.

| Tier | Rule |
|---|---|
| Drop / Reject | Low impact + high effort |
| P1 Critical / Fast-Track | Supplied portfolio rank in the top 15% (configurable), or high impact + high urgency + effort not high |
| P2 Quick Wins | High impact + low effort |
| P3 Strategic / Planned | High impact + high effort |
| P4 Backlog | Low impact + low urgency |
| Defer | Lower mid-range score band (1.5 to less than 2.25) |
| _Mid-range policy_ | Ordered rules from `midrange_policy`: score ≥ 3.0 → P2 (effort < 4.5) or P3; score 2.25 to less than 3.0 → P4 Backlog; score 1.5 to less than 2.25 → Defer; else Drop |

All rubric policies are confirmed for v1 (`status: "confirmed"`), so mid-range
results use `basis: "rule"`. For P1, the confirmed score rule applies when no
ranking is provided; supplying `portfolio_rank` and `portfolio_size` on the
parse request applies the portfolio rank rule directly. Setting
`midrange_policy.status` to `provisional` or `p1_policy.status` to
`single_request_proxy` restores the flagged test modes. The analyst still
confirms every tier and can override it at the approval endpoint.

The full 9 × 9 × 9 rating truth table is covered by
`tests/test_scorer.py::test_full_tier_truth_table_partitions_every_combination`
and summarised in [`../docs/tier-truth-table.md`](../docs/tier-truth-table.md).
All 729 combinations map to exactly one tier; currently P1 28, P2 195, P3 36,
P4 117, Defer 179, Drop 174.

### Portfolio batch ranking

`POST /api/v1/intake/portfolio-rank` accepts `{ "demand_ids": [...] }` (omit
`demand_ids` to rank every stored demand) and an optional `top_fraction`
override. It orders demands by score and the rubric tie-break order:

1. `priority_score desc`
2. `effort asc`
3. `impact desc`
4. `urgency desc`
5. `created_at asc`
6. `demand_id asc`

Ranks within `top_fraction` (default `p1_policy.portfolio_rank_top_fraction`,
0.15) become `P1`; other ranks are recomputed without the single-request P1
rule. Stored payloads are updated with `portfolio_rank`, `portfolio_size`,
`portfolio_percentile` and a `portfolio_ranked` audit entry.

## Reviewing and accepting extracted values

The approval request carries the PMO analyst's reviewed values in
`confirmed_values`, alongside `approved_by`, `confirmed_tier` and `notes`. The
values are the extracted demand fields, the financial forecast and the resource
lines. This lets the UI save corrections and accept the tier in one action.

The store compares the reviewed values with the extracted values, applies the
corrections (including optional `ratings`, which recompute `priority_score`),
sets the financial and resource `unconfirmed` flags to false and rechecks
completeness against the corrected demand.

**Hard gate and waiver:**

- Missing required fields block approval even if a waiver is supplied. The API
  returns HTTP 409 with `detail.code: "required_fields_missing"`, lists the
  missing fields and records `approval_blocked` in the audit log; the payload
  stays `pending_pmo_review`.
- Remaining ambiguous/unconfirmed follow-up items need a non-empty
  `waiver_reason` (HTTP 409 `detail.code: "waiver_required"` without it). When
  supplied, the audit log records `approval_with_waiver` and the review stores
  `waiver_applied: true` plus `waiver_reason`.

**Tier override calibration:**

- Changing the recommended tier requires `override_reason_code` (one of
  `missing_context`, `strategic_priority`, `capacity_change`,
  `risk_compliance`, `data_quality`, `other`); otherwise the API returns HTTP
  422.
- Every successful approval stores `clarity_demand.tier_decision` with the
  recommended tier, confirmed tier, `overridden`, `override_reason_code`,
  optional note, `ratings_corrected`, `corrected_fields`, recorder and time.
- `GET /api/v1/meta/calibration-report` aggregates reviewed count, match rate,
  override reason counts, disagreements and waiver/rating-correction counts.

The audit log appends `values_corrected`/`values_confirmed`, then
`approval_with_waiver` if applicable, then `tier_overridden` if applicable,
then `pmo_approved`. Acceptance remains a mock state transition; nothing is
sent to Clarity.

Example request body:

```json
{
  "approved_by": "pmo@example.com",
  "confirmed_tier": "P2",
  "confirmed_values": {
    "name": "Customer self-service portal",
    "description": "Let customers update their details online.",
    "sponsor": "Priya Raman",
    "business_unit": "Customer Operations",
    "request_type": "new_capability",
    "requested_start_date": "2027-01-01",
    "requested_end_date": "2027-06-30",
    "financial_forecast": {
      "currency": "USD",
      "fiscal_period": "FY2027-Q1",
      "capex": 0,
      "opex": 120000,
      "benefit": 450000
    },
    "resources": [
      {
        "role": "Developer",
        "fte_min": 2,
        "fte_max": 2,
        "duration_weeks_min": 12,
        "duration_weeks_max": 12,
        "confidence": 0.7,
        "unconfirmed": true
      }
    ]
  },
  "notes": "Confirmed the sponsor and budget with the requester."
}
```

## Clarity field mapping and sandbox validation

`app/data/clarity_field_mapping.json` maps internal payload fields to CA
Clarity field names/IDs, lookup codes (`request_type`, `tier`), resource-line
fields and format rules (dates, currency, fiscal period).

| Endpoint / artefact | Purpose |
|---|---|
| `GET /api/v1/meta/clarity-mapping` | Return the mapping document with field IDs and lookups. |
| `POST /api/v1/intake/{demand_id}/clarity-validation` | Dry-run validate a stored payload; returns `validation_status`, `ready_for_import`, `mapped_record`, `errors` and `warnings`. |
| `samples/clarity_sandbox_import.json` | Example Clarity sandbox import fixture covering every mapped target. |
| `scripts/validate_clarity_mapping.py` | CLI dry run: pass a saved payload JSON file, or `--check-fixture` to check the fixture against the mapping. |

`ready_for_import` is true only when the mapping is valid *and* the payload is
PMO-approved. The validator never submits to Clarity.

## Contract artefacts

Pydantic models are the source of truth. Regenerate the checked-in files:

```bash
cd backend
.venv/bin/python scripts/export_contracts.py
```

This writes:

- `openapi.yaml` and `openapi.json`
- `app/data/clarity_demand_schema.json` (the generated development mock schema)
- `app/data/clarity_demand_schema.confirmed.json` (the generated confirmed v1 schema)

The reference data files (`strategic_objectives.json`, `scoring_rubric.json`,
`baseline_metrics.json`, `clarity_field_mapping.json`) are plain JSON and are
not regenerated by this script.

## Tests

```bash
cd backend
.venv/bin/python -m pytest
```

The suite covers the scoring formula and every tier branch, the full 729-
combination tier truth table, date/duration parsing, fallback extraction
against the three samples, the completeness brief, the API lifecycle (parse →
get → approve → list), the hard completeness gate, waiver and override-reason
capture, the calibration report, Clarity mapping/sandbox dry-run validation,
portfolio batch ranking, LLM JSON parsing and JSON Schema validation of a
generated payload.

## Design notes

- **Confirmed Clarity schema.** The v1 contract is confirmed and served from
  `app/data/clarity_demand_schema.confirmed.json`; payloads report
  `meta.schema_source: "clarity"`. Set `CLARITY_SCHEMA_SOURCE=mock` for the
  generated development mock, or point `CLARITY_SCHEMA_PATH` at a newer
  confirmed schema.
- **Offline fallback.** The API never depends on the LLM to return a valid
  payload. If the key is missing or the call fails, the deterministic parser is
  used and `meta.extraction_source` says so.
- **Server-side scoring.** The score is always recomputed from the three
  ratings, so a model arithmetic slip cannot reach the payload.
- **Review gate.** Nothing is submitted to Clarity. Acceptance is a mock state
  transition recorded in the audit log. The analyst's corrected values are
  applied and completeness is rechecked before the mock approval is recorded.
- **In-memory store.** v1 keeps payloads in process memory. Restarting the
  server clears them; an external store can replace `repositories/memory_store.py`.

## PRD open items (confirmed)

All open items are confirmed for v1 (`GET /api/v1/meta/open-items` reports
`ready: true`, 6 of 6 resolved).

| Open item | Confirmed v1 state |
|---|---|
| CA Clarity version and demand object schema | Confirmed v1 JSON Schema at `app/data/clarity_demand_schema.confirmed.json`; `meta.schema_source: "clarity"`. |
| Organisation strategic objectives list | 8 confirmed objectives in `app/data/strategic_objectives.json`. |
| Definition of each 1–5 rating | Confirmed anchors in `app/data/scoring_rubric.json` `rating_definitions`. |
| Mid-range ratings | Confirmed rules: ≥3.0 → P2 (effort <4.5) or P3; 2.25–<3.0 → P4 Backlog; 1.5–<2.25 → Defer; <1.5 → Drop. Results use `basis: "rule"`. |
| P1 portfolio ranking | Confirmed score rule (high impact + high urgency + effort not high). Supplied `portfolio_rank` + `portfolio_size` still applies the rank rule. |
| Baseline metrics and requester-contact source | Measurement plan confirmed in `app/data/baseline_metrics.json`; numeric baselines are recorded at pilot start per the PRD. Requester contact details come from the request `requester` object. |

`/health` reports `schema_source`, `open_items_resolved`, `open_items_total` and
`open_items_ready`. To use the generated development mock contract, set
`CLARITY_SCHEMA_SOURCE=mock`; that intentionally marks the schema item open.
