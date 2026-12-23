# User stories, acceptance criteria and test traceability

These stories cover the v1 reference implementation of the **AI Demand Intake
plug-in for CA Clarity**. Each story has an ID, a persona, and Given/When/Then
acceptance criteria. The traceability table at the end links stories to the
API/UI surface and the automated tests that exercise them.

## Personas

- **Requester** — submits a demand as natural-language text.
- **PMO analyst** — reviews completeness, clarifies ambiguous fields, edits
  extracted values and accepts the tier (with an override reason if needed).
- **PMO lead / governance** — monitors calibration, audit history and
  Clarity-readiness; confirms nothing is auto-submitted.
- **Platform admin** — configures the schema source and reference data.

## Stories

### US-01 — Requester submits a natural-language demand

**As a** requester, **I want** to paste an email, chat or form request and get a
structured Clarity-ready payload **so that** the PMO can review it without
re-keying.

**Acceptance criteria**

- **Given** a request with requester details, **when** I call
  `POST /api/v1/intake/parse`, **then** the response contains extracted fields,
  three 1–5 ratings, a server-computed priority score, a recommended tier,
  financial/resource normalisation and completeness results.
- **Given** no LLM key is configured, **when** I parse a request, **then** the
  deterministic fallback still returns a valid payload labelled
  `meta.extraction_source: "fallback"`.
- **Given** a request needs follow-up, **when** it is parsed, **then** the
  payload is held at `pending_pmo_review` with a follow-up brief and nothing is
  submitted to Clarity.

### US-02 — PMO analyst receives a consolidated clarification brief

**As a** PMO analyst, **I want** missing and ambiguous fields explained with
requester contact details **so that** I know exactly what to ask.

**Acceptance criteria**

- **Given** missing required fields, **when** the payload is returned, **then**
  `completeness.missing_fields` lists them and `follow_up_brief` contains one
  question and reason per item.
- **Given** requester contact exists, **when** the brief is rendered, **then**
  the contact appears once per clarification item and the UI shows one
  consolidated Clarifications block.
- **Given** ambiguous or unconfirmed values, **when** completeness is assessed,
  **then** they are flagged separately from truly missing fields.

### US-03 — PMO analyst corrects values and accepts in one action

**As a** PMO analyst, **I want** to edit extracted values and accept them with
the tier in one action **so that** corrections and approval are recorded
together.

**Acceptance criteria**

- **Given** a pending payload, **when** I submit `confirmed_values` and
  `approved_by` to `POST /api/v1/intake/{demand_id}/approve`, **then** the
  values are applied, completeness is rechecked and the audit log records
  `values_corrected` or `values_confirmed` before `pmo_approved`.
- **Given** corrected rating values, **when** they are accepted, **then** the
  priority score is recomputed server-side and the tier decision records
  `ratings_corrected: true`.
- **Given** acceptance succeeded, **when** I retrieve the payload, **then**
  fields are read-only in the UI and the review status is `approved`.

### US-04 — Completeness gate blocks missing required fields

**As a** PMO lead, **I want** acceptance blocked while required fields are
missing **so that** incomplete demands cannot reach the Clarity payload stage.

**Acceptance criteria**

- **Given** a payload with missing required fields, **when** approval is
  attempted (with or without a waiver), **then** the API returns HTTP 409 with
  `code: "required_fields_missing"`, lists the missing fields and keeps the
  review status `pending_pmo_review`.
- **Given** a blocked attempt, **then** the audit log records
  `approval_blocked` and does not record `pmo_approved`.
- **Given** the analyst supplies the missing values in `confirmed_values`,
  **when** completeness is rechecked and passes, **then** approval can proceed.

### US-05 — Ambiguous or unconfirmed fields need a waiver reason

**As a** PMO lead, **I want** ambiguous or unconfirmed fields accepted only
with an explicit waiver reason **so that** exceptions are visible and auditable.

**Acceptance criteria**

- **Given** a payload with only ambiguous/unconfirmed follow-up items, **when**
  approval is attempted without `waiver_reason`, **then** the API returns HTTP
  409 with `code: "waiver_required"` and the payload remains pending.
- **Given** a non-empty `waiver_reason`, **when** approval is submitted, **then**
  the review records `waiver_applied: true`, the audit log records
  `approval_with_waiver`, and the API response surfaces the waiver.
- **Given** an ambiguous item was actually resolved by the analyst's
  `confirmed_values`, **then** no waiver is required.

### US-06 — Tier overrides capture a reason code for calibration

**As a** PMO analyst, **I want** to override the recommended tier with a
structured reason **so that** the pilot can measure disagreements and tune the
rubric.

**Acceptance criteria**

- **Given** I change the recommended tier without `override_reason_code`,
  **then** the API rejects the request (HTTP 422) and keeps the payload pending.
- **Given** I change the tier with a valid reason code, **when** approval
  succeeds, **then** `clarity_demand.tier_decision` stores the recommended
  tier, confirmed tier, reason code, optional note, whether ratings were
  corrected and the corrected fields.
- **Given** approved demands exist, **when** I call
  `GET /api/v1/meta/calibration-report`, **then** it reports reviewed count,
  match rate, override counts by reason code and the most common tier
  disagreements.

### US-07 — Deterministic tier decisions for every rating combination

**As a** PMO lead, **I want** every 1–5 rating combination to map to exactly one
tier **so that** scoring is predictable and threshold changes cannot silently
drop a combination.

**Acceptance criteria**

- **Given** all 9 × 9 × 9 half-point rating combinations, **when** scoring and
  tier selection run, **then** each returns one tier with a label, action and
  rationale, and all six tiers are represented.
- **Given** fixed impact and urgency, **when** effort increases, **then** the
  score never increases.
- **Given** a changed mid-range threshold, **when** the full table runs, **then**
  every combination still maps to a tier with basis `rule`.

### US-08 — Clarity field mapping and sandbox dry-run validation

**As a** platform admin, **I want** a fixture-backed field mapping and dry-run
validator **so that** payload issues are caught before a Clarity import.

**Acceptance criteria**

- **Given** the mapping document, **when** I call
  `GET /api/v1/meta/clarity-mapping`, **then** it returns field IDs, target
  names, lookup codes and format rules, and the sandbox fixture covers every
  mapped target.
- **Given** a valid payload, **when** I call
  `POST /api/v1/intake/{demand_id}/clarity-validation`, **then** it returns the
  mapped Clarity record with errors/warnings; `ready_for_import` is false until
  the payload is approved.
- **Given** missing fields, invalid lookup codes or bad formats, **then** the
  dry run returns `validation_status: "invalid"` with field-level error codes
  and still never submits anything to Clarity.

### US-09 — Batch portfolio ranking applies the P1 top-fraction rule

**As a** PMO lead, **I want** to rank a set of demands together **so that** P1
is assigned by portfolio position rather than by a single-request proxy.

**Acceptance criteria**

- **Given** stored demands, **when** I call
  `POST /api/v1/intake/portfolio-rank`, **then** demands are ordered by score
  with deterministic tie-breaks (lower effort, higher impact, higher urgency,
  earlier creation, demand ID) and ranks 1..N are returned.
- **Given** the configured top fraction (or a request override), **then** only
  ranks within the top fraction become `P1`; other tiers are recomputed without
  the P1 score rule.
- **Given** ranking completed, **then** stored payloads expose
  `portfolio_rank`, `portfolio_size`, `portfolio_percentile` and a
  `portfolio_ranked` audit entry.

### US-10 — Governance sees traceability and a mock-only gate

**As a** governance reviewer, **I want** source traceability, an immutable audit
log and a clear mock-only state **so that** I can trust the review trail.

**Acceptance criteria**

- **Given** a generated payload, **then** traceability links fields to source
  snippets and the audit log records extraction, completeness, scoring, review
  blocks/waivers/overrides and approval.
- **Given** any state, **then** no endpoint submits to CA Clarity; approval and
  validation responses say nothing was submitted.

### US-11 — Platform admin can see readiness and configuration

**As a** platform admin, **I want** health and confirmation status endpoints
**so that** I know which schema/reference data is active.

**Acceptance criteria**

- **Given** default configuration, **when** I call `GET /health`, **then** it
  reports the active schema source and open-item readiness counts.
- **Given** confirmed reference data, **when** I call
  `GET /api/v1/meta/open-items`, **then** all items report resolved, and
  switching to mock schema marks the schema item open again.

## Story → surface → test traceability

| Story | API / UI surface | Primary automated tests |
|---|---|---|
| US-01 | `POST /api/v1/intake/parse`, widget Analyze flow | `backend/tests/test_api.py`, `test_fallback.py`, `test_payload_schema.py` |
| US-02 | `completeness` block, widget Clarifications | `backend/tests/test_completeness.py`, `test_api.py::test_incomplete_request_returns_pmo_brief` |
| US-03 | `POST /api/v1/intake/{demand_id}/approve` | `test_api.py::test_parse_get_list_and_approve`, `test_api.py::test_approve_applies_corrections_and_rechecks_completeness`, `test_review_gate.py::test_rating_corrections_update_score_and_are_recorded` |
| US-04 | Approval hard gate (409) | `test_review_gate.py::test_missing_required_fields_block_approval_even_with_waiver` |
| US-05 | `waiver_reason`, `approval_with_waiver` audit | `test_review_gate.py::test_ambiguous_contact_requires_waiver_then_records_it` |
| US-06 | `override_reason_code`, `tier_decision`, calibration report | `test_review_gate.py::test_tier_override_requires_reason_code`, `test_review_gate.py::test_calibration_report_summarises_overrides` |
| US-07 | Rubric-driven scorer | `test_scorer.py::test_full_tier_truth_table_partitions_every_combination`, `test_scorer.py::test_changed_midrange_threshold_still_maps_every_combination` |
| US-08 | `GET /api/v1/meta/clarity-mapping`, `POST /api/v1/intake/{demand_id}/clarity-validation`, `scripts/validate_clarity_mapping.py`, `samples/clarity_sandbox_import.json` | `test_clarity_mapping.py` |
| US-09 | `POST /api/v1/intake/portfolio-rank` | `test_portfolio.py` |
| US-10 | `traceability`, `audit_log`, `review` | `test_api.py`, `test_review_gate.py`, `test_payload_schema.py` |
| US-11 | `GET /health`, `GET /api/v1/meta/open-items` | `test_contract.py`, `test_open_items.py` |

See [`docs/tier-truth-table.md`](tier-truth-table.md) for the full tier coverage
summary.
