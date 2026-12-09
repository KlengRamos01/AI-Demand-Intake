# AI Demand Intake Plug-in for CA Clarity (v1)

Local reference implementation of the AI Demand Intake plug-in described in the
PRD and the Triage Process Map. It converts a natural-language demand request
into a validated, scored, Clarity-ready JSON payload with source traceability,
an audit log and a PMO review gate.

## Deliverables

| Deliverable | Location | Status |
|---|---|---|
| Executable backend + OpenAPI contract + README | `backend/` | Complete (Phases 1–2) |
| Standalone web component | `web-component/` | Complete (Phase 3; editable review added) |
| Next.js demo shell | `frontend/` | Complete (Phase 4; UI synced) |
| OpenCode working journal | `AI Working Journal - OpenCode.md` | Complete (Phase 5; editable review logged) |

## How it maps to the PRD

| PRD feature | Implementation |
|---|---|
| 1. Natural-language parsing | `POST /api/v1/intake/parse` (LLM + fallback) |
| 2. Completeness validation + PMO brief | `completeness` block with `missing_fields` and `follow_up_brief` |
| 3. Financial + resource normalisation | `financial_forecast` and `resources[]` |
| 4. Alignment, scoring, triage tiers | `ratings`, `priority_score`, `triage` |
| 5. Clarity payload + review gate | `clarity_demand`, `traceability`, `audit_log`, `review` |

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
- A collapsible **What do the tiers mean?** guide explains P1–Drop and
  highlights the recommended tier.
- The duplicate completeness badge was removed from the result header; tier
  basis and confirmation flags are shown in the tier guidance panel.
- One **Accept values & tier** action sends the reviewed values, analyst name,
  chosen tier and note together. The server records whether values were
  corrected or confirmed, rechecks completeness and then records the mock
  approval. Accepted values become read-only.

## Repository layout

```
backend/        FastAPI service, Pydantic contract, mock Clarity schema, tests
web-component/  Standalone <ai-demand-intake> custom element (no build step)
frontend/       Next.js + Tailwind demo shell
```

## Known open items carried from the PRD

- The real CA Clarity demand object schema is unconfirmed; the payload uses a
  documented mock (`meta.schema_source: "mock"`).
- Mid-range ratings (2 to <4.5) use provisional score-band rules flagged for
  analyst confirmation.
- P1 is defined by portfolio rank in the process map; single requests use a
  high-impact + high-urgency proxy flagged `portfolio_rank_required`.
- The strategic objectives list, rating definitions and baseline metrics are
  mock placeholders.
