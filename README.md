# AI Demand Intake Plug-in for CA Clarity (v1)

Local reference implementation of the AI Demand Intake plug-in described in the
PRD and the Triage Process Map. It converts a natural-language demand request
into a validated, scored, Clarity-ready JSON payload with source traceability,
an audit log and a PMO review gate.

_Last updated: Dec 23, 2026 — open PRD items confirmed, six-tier policy
(finalised Backlog/Defer split), review gate, calibration, Clarity mapping and
portfolio batch ranking added; Word documents and contracts synced._

## Deliverables

| Deliverable | Location | Status |
|---|---|---|
| Executable backend + OpenAPI contract + README | `backend/` | Complete (Phases 1–2) |
| Standalone web component | `web-component/` | Complete (Phase 3; editable review added) |
| Next.js demo shell | `frontend/` | Complete (Phase 4; UI synced) |
| OpenCode working journal | `AI Working Journal - OpenCode.md` | Complete (updated Dec 23, 2026) |
| PRD Word document | `PRD AI Demand Intake Plug-in for CA Clarity (v1).docx` | Updated Dec 23, 2026 (confirmed v1, six tiers, gate/calibration/mapping updates) |
| Triage process map Word document | `AI Demand Intake Triage Process Map.docx` | Updated Dec 23, 2026 (diagram, tier table and gate updates) |
| Working journal Word document | `AI Working Journal AI Demand Intake PRD and Process Map.docx` | Updated Dec 23, 2026 (confirmation and implementation log) |
| User stories, acceptance criteria and traceability | `docs/user-stories.md` | Complete |
| Tier truth-table coverage | `docs/tier-truth-table.md` | Complete |

## How it maps to the PRD

| PRD feature | Implementation |
|---|---|
| 1. Natural-language parsing | `POST /api/v1/intake/parse` (LLM + fallback) |
| 2. Completeness validation + PMO brief | `completeness` block with `missing_fields` and `follow_up_brief` |
| 3. Financial + resource normalisation | `financial_forecast` and `resources[]` |
| 4. Alignment, scoring, triage tiers | `ratings`, `priority_score`, `triage` |
| 5. Clarity payload + review gate | `clarity_demand`, `traceability`, `audit_log`, `review` |
| Hard completeness gate + waiver | `POST /api/v1/intake/{demand_id}/approve` blocks missing fields; ambiguous items need `waiver_reason` |
| Tier override calibration | `override_reason_code`, `tier_decision`, `GET /api/v1/meta/calibration-report` |
| Clarity field mapping + sandbox dry run | `clarity_field_mapping.json`, `GET /api/v1/meta/clarity-mapping`, `POST /api/v1/intake/{demand_id}/clarity-validation`, `backend/samples/clarity_sandbox_import.json` |
| Portfolio batch ranking | `POST /api/v1/intake/portfolio-rank` ranks stored demands and applies the top-fraction P1 rule |

## Quickstart (backend)

```bash
cd backend
uv venv --python 3.12
uv pip install -r requirements.txt
cp .env.example .env          # optional: add GEMINI_API_KEY
.venv/bin/uvicorn app.main:app --reload --port 8000
```

Open <http://localhost:8000/docs>.

See [`backend/README.md`](backend/README.md) for configuration and API details.

## Quickstart (UI)

With the backend running on port 8000, either serve the standalone component:

```bash
python3 -m http.server 5500 --directory web-component
# open http://localhost:5500
```

or run the Next.js + Tailwind demo:

```bash
cd frontend
npm install
npm run dev
# open http://localhost:3000
```

If the API is offline, use **Load demo payload** in the component to explore the
full contract in local demo mode. Acceptance is a mock gate; nothing is submitted
to CA Clarity.

## UI behaviour

The result view is deliberately compact:

- An **Extracted values** card shows the name, description, sponsor, business
  unit, request type, requested dates, financial forecast and resource lines.
  The PMO analyst can correct any field and add or remove resource lines.
- Missing and ambiguous fields are consolidated into one **Clarifications**
  block with a short missing/confirm summary and human-readable field labels.
- The requester's follow-up contact appears once, not against every
  clarification.
- A collapsible **What do the tiers mean?** guide explains all tiers,
  including P4 Backlog and Defer, and highlights the recommended tier.
- The duplicate completeness badge was removed from the result header; tier
  basis and confirmation flags are shown in the tier guidance panel.
- One **Accept values & tier** action sends the reviewed values, analyst name,
  chosen tier, override reason code, optional waiver reason and note together.
  The server records whether values were corrected or confirmed, rechecks
  completeness, enforces the hard completeness gate, requires a waiver for
  remaining ambiguous/unconfirmed items, requires an override reason code when
  changing the tier, and then records the mock approval. Accepted values become
  read-only.
- After acceptance the result shows any waiver reason, tier override / reason
  code and whether ratings were corrected. Nothing is ever submitted to Clarity.

## Repository layout

```
backend/        FastAPI service, Pydantic contract, confirmed Clarity schema, tests
docs/           User stories, acceptance criteria and tier truth-table coverage
web-component/  Standalone <ai-demand-intake> custom element (no build step)
frontend/       Next.js + Tailwind demo shell
```

## PRD open items (confirmed)

All open items are confirmed for v1 and reported by
`GET /api/v1/meta/open-items` (and summarised in `/health` as
`open_items_ready: true`).

| Item | Confirmed v1 state |
|---|---|
| CA Clarity demand object schema | Confirmed v1 JSON Schema at `backend/app/data/clarity_demand_schema.confirmed.json`; payloads report `meta.schema_source: "clarity"`. Set `CLARITY_SCHEMA_SOURCE=mock` for development. |
| Mid-range ratings (2 to <4.5) | Confirmed rules: score 2.25–<3.0 → P4 Backlog; 1.5–<2.25 → Defer; ≥3.0 → P2 (effort <4.5) or P3; <1.5 → Drop. Results use `basis: "rule"`. |
| P1 rule | Confirmed score rule: high impact + high urgency + effort not high. Supplying `portfolio_rank` and `portfolio_size` still applies the portfolio rank rule. |
| Strategic objectives, rating definitions, baselines | Confirmed reference data in `strategic_objectives.json`, `scoring_rubric.json` and `baseline_metrics.json`; numeric baselines are measured at pilot start as specified in the PRD. |

The confirmation metadata (who/when/status) lives in the reference-data JSON.
See [`backend/README.md`](backend/README.md#prd-open-items-confirmed) for details.

## Review, mapping and prioritisation improvements

- **User stories and traceability.** [`docs/user-stories.md`](docs/user-stories.md)
  defines personas, Given/When/Then acceptance criteria and a story-to-test
  traceability matrix. The full 729-combination tier coverage is summarised in
  [`docs/tier-truth-table.md`](docs/tier-truth-table.md).
- **Hard approval gate and waiver.** Missing required fields block acceptance
  with HTTP 409 (audited as `approval_blocked`). Remaining ambiguous or
  unconfirmed items require a `waiver_reason` and are audited as
  `approval_with_waiver`.
- **Override calibration.** A tier override requires `override_reason_code`.
  Each approval stores a `tier_decision` (recommended vs confirmed tier, reason
  code, note, ratings corrected, corrected fields).
  `GET /api/v1/meta/calibration-report` aggregates match rate, reasons and
  disagreements.
- **Clarity mapping and sandbox dry run.** `backend/app/data/clarity_field_mapping.json`
  maps payload fields to Clarity field IDs, lookup codes and formats.
  `POST /api/v1/intake/{demand_id}/clarity-validation` returns a dry-run mapped
  record with errors/warnings and `ready_for_import`. The fixture is in
  `backend/samples/clarity_sandbox_import.json`.
- **Portfolio batch ranking.** `POST /api/v1/intake/portfolio-rank` ranks stored
  demands with documented tie-breaks and applies the configured top-fraction
  P1 rule, updating `triage` and appending `portfolio_ranked` to the audit log.
- **Tests.** Backend tests cover the gate, waiver, override capture,
  calibration, mapping, portfolio ranking, full tier truth table and all
  existing flows (72 tests passing). The PRD, Process Map and Word working
  journal were updated on Dec 23, 2026 to reflect these changes.
