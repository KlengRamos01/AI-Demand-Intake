# AI Working Journal: AI Demand Intake PRD and Process Map

Dec 8, 2026 · @OpenCode · updated Dec 23, 2026

This is the OpenCode working journal. It continues the Claude journal dated
Dec 7, 2026 and covers the build from start to finish, plus the later screen
cleanup, editable review, confirmed v1 business items and review/mapping/
ranking improvements. The three Word documents were updated on Dec 9, 2026 to
match the editable review flow and again on Dec 23, 2026 to reflect the
confirmed v1 items and today's implementation updates.

In plain terms: I built the server, the browser widget and the demo website. The
server uses a free Gemini AI service to read a request, with fixed backup rules
when the AI is unavailable. I kept the five features and the scoring formula
from the Claude journal, but I flagged the places where the plan was still
unclear. I also simplified the result screen so it shows clarifications once and
explains what the priority bands mean. The PMO can now correct the extracted
fields and accept them together with the priority band.

Two names appear often below. **PMO** is the portfolio management office, the
team that reviews requests. **Clarity** is CA Clarity, the system where demand
records are entered.

## How this connects to the Claude journal

The Claude journal set the plan. I treated those decisions as settled unless
there was a clear gap:

- The plan stays at five features. The PMO follow-up is part of feature 2.
- The priority score is `(impact + urgency) / effort`, using 1–5 ratings and a
  0.4–10 result. This replaces Claude's original 0–100 scoring method.
- The tier policies and actions come from the process map. The tiers were
  later split into six (P1–P4, Defer, Drop) with a confirmed mid-range policy.
- Claude left a gap for middle scores (2 to under 4.5). I first filled that gap
  with temporary rules marked for PMO confirmation; the business confirmed the
  mid-range and P1 policies on Dec 23, 2026, so results now use
  `basis: "rule"`.

## What is in the repository

- `backend/` — the server that reads a request, fills in fields, scores it,
  checks for missing information and holds it for PMO review.
- `web-component/` — the self-contained browser widget that shows the result.
- `frontend/` — the small demo website (Next.js and Tailwind) that hosts the
  widget.
- `README.md` and the other readmes — setup, usage and known open items.
- This journal.

## Decision labels

- **Accepted** — you agreed with what I proposed or built.
- **Challenged** — I raised a problem, gap or risk.
- **Overrode** — you replaced my choice with yours.
- **Directed** — you added a requirement.
- **Open** — still needs a business or Clarity decision.

## Decision log

| # | Area | What happened | Decision | Result |
|---|---|---|---|---|
| 1 | Original plan | Kept five features; the PMO follow-up is part of feature 2. | Accepted (from Claude) | The plan was not rewritten. The server and screen follow the five features. |
| 2 | Scoring | Use `(impact + urgency) / effort` with 1–5 ratings and a 0.4–10 score. | Accepted (from Claude) | The server calculates the score and shows the three ratings with reasons. |
| 3 | Priority bands | Use P1, P2, P3, P4 and Drop. | Accepted (from Claude) | The labels, actions and confirmation rule are shared by the server and screen. |
| 4 | Middle scores | Claude left scores from 2 to under 4.5 without a band. I added temporary score ranges and marked them for PMO confirmation. | Challenged → accepted with a flag | Implemented. Every temporary band asks the PMO to confirm it. |
| 5 | P1 rule | P1 normally means the top 10–15% of all requests. One request cannot know that ranking, so I used a stand-in: high impact + high urgency + effort not high. | Challenged → accepted with a flag | Implemented with a “needs portfolio ranking” flag. The PMO must confirm P1. |
| 6 | Clarity fields | The real Clarity version and field list were not confirmed. I used a clearly labelled placeholder instead of pretending it was real. | Challenged → accepted | The placeholder field list is documented. Replacing it with the real Clarity fields remains open. |
| 7 | Backend | Built the server with Python and a web framework (FastAPI), with data rules and the `uv` package manager. | Accepted | The server, technical docs and health check work. |
| 8 | Data format | Use a fixed top-level structure and reject unexpected fields. | Accepted | Tested against the placeholder Clarity field list. |
| 9 | Failure behaviour | If the AI key is missing, the AI times out, or it returns bad data, the system must still return a usable request. | Directed → accepted | Fixed backup rules fill the gaps. Warnings show whether the result came from the AI, a mix of AI and backup rules, or backup rules only. |
| 10 | First AI service | Use a free hosted AI service instead of OpenAI. I first tried OpenRouter's free Gemma model. | Directed | One request worked end-to-end. Later calls hit the free service's limit on how many requests it allows (`429`). |
| 11 | AI switch | You replaced OpenRouter with the free Gemini service. | Overrode | OpenRouter was removed. The server now uses Gemini and the Gemini key. |
| 12 | Gemini model | The older Gemini 2.5 Flash model is retired. I picked Gemini 3.5 Flash-Lite because it is on the free plan and returns data in a set format. | Challenged → accepted | The live check passed. The model can be changed in the settings. |
| 13 | Gemini setup | Use the Gemini service with a set response format, no stored conversations and a minimal thinking budget. | Accepted | Implemented. The response reader handles the expected reply and a simpler backup shape. |
| 14 | Key handling | Keep the Gemini key in the local settings file, remove the old OpenRouter key and never put the key in this journal. | Directed → accepted | The settings files were updated. The old key was removed. The Gemini key stays in `backend/.env`. |
| 15 | Missing information | List each missing or unclear field with the question, the reason and the requester contact. Version 1 does not contact the requester. | Accepted | Implemented. Missing contact details are flagged to the PMO team. |
| 16 | Money and resources | Put the budget into a financial period, currency, capital and operating costs (capex and opex) and benefit. Put roles, full-time equivalent (FTE) and duration into ranges. | Accepted | Implemented. Unclear lines go to the reviewer. |
| 17 | Approval gate | Every request stays at “pending PMO review”. Approval is a test-only step. Nothing is sent to Clarity. Band changes are recorded. | Accepted | Implemented and tested. The record shows band changes and test approvals. |
| 18 | Browser widget | Build a self-contained browser widget with a backend address, notifications when a request is parsed or approved, and an offline demo. | Accepted | Implemented. The standalone demo needs no build step. |
| 19 | Wrong web address | The widget called a web address that does not exist and could double the `/api/v1` part of the address. I fixed the address handling. | Challenged → fixed | The widget now strips a trailing `/api/v1`. No fake address was added. |
| 20 | Demo website | Host the widget in a small demo site (Next.js and Tailwind) and copy the widget files into it. | Accepted | The copy step and the full build pass. |
| 21 | Testing | Check the server, data format, widget and Gemini connection together. | Accepted | 55 backend tests pass. The live Gemini check passed. The complete sample used the AI. Two sparse samples used a mix of AI and backup rules. The demo build passed. |
| 22 | Still open | Real Clarity fields, the list of business goals, starting measurements, what the 1–5 ratings mean, where contact details come from, and PMO confirmation of the temporary bands and P1 stand-in. | Open | Listed in the readmes. I did not invent business confirmation. |
| 23 | Screen cleanup | You asked for one clarification summary, no repeated requester/contact details in that part, less clutter and labels explaining the priority bands. | Directed | Built one Clarifications block, one contact line, readable field names and an expandable P1–Drop guide. Removed the duplicate badge. The demo was synced and the build passed. |
| 24 | Editable review | You asked that each extracted field be shown in detail, that the PMO can edit it, and that accepting those values happen in the same step as confirming the priority band. | Directed | Added an Extracted values card for the name, description, sponsor, business unit, request type, dates, money and resource lines. The PMO can correct them, add or remove resource lines, and use one **Accept values & tier** button. The server applies the corrections, rechecks completeness and records whether values were corrected or confirmed before the mock approval. The fields become read-only after acceptance. 55 backend tests pass; the demo build passes. |
| 25 | Word documents | You asked me to update all three provided Word documents to match the editable review flow. | Directed | Updated the PRD, the Process Map and the Claude journal. The PRD now describes the editable review gate and combined acceptance; the map explains the same review step; the journal records the later OpenCode work and checks. |
| 26 | Backlog vs Defer | You asked to split P4 Backlog/Defer: higher scores in 1.5 to less than 3.0 go to Backlog and lower scores go to Defer. | Directed | Split score 2.25 to less than 3.0 into P4 Backlog and 1.5 to less than 2.25 into DEFER. The rubric, scorer, API contract, tier guide and demo payload were updated; the P4 priority review remains shared and flagged provisional until confirmed. |
| 27 | Open PRD items | You confirmed all open items are done. | Directed → confirmed | Recorded business confirmation in the strategic objectives, scoring rubric and baseline metrics files. Adopted the v1 confirmed Clarity schema at `app/data/clarity_demand_schema.confirmed.json` with `meta.schema_source: "clarity"`. Mid-range and P1 rules now produce `basis: "rule"`. `/api/v1/meta/open-items` reports 6 of 6 resolved and `/health` reports `open_items_ready: true`. |

## Problems I raised

- **Middle scores.** The process map only covered high and low scores. I added
  temporary bands instead of leaving requests without a priority.
- **P1 by ranking.** One request cannot be ranked against the whole portfolio. I
  used a stand-in rule and made the missing ranking clear.
- **Clarity fields.** The real Clarity field list was not confirmed. I kept a
  documented placeholder and made that visible.
- **Free OpenRouter service.** It worked once and then hit rate limits. I added
  better error messages, but did not pretend the service was reliable. You then
  moved to Gemini.
- **Older Gemini model.** The older model was retired, so I chose a current
  free-plan model.
- **Wrong web address.** The widget called an address that did not exist and
  could double part of the backend address. I fixed the widget instead of
  creating a fake address.
- **Busy result screen.** The first version repeated contact details against
  every clarification and showed two lists for the same thing. I merged them
  into one Clarifications block and kept one contact line.

## What you changed or asked for

- Keep the plan at five features.
- Keep `(impact + urgency) / effort`; do not go back to the 0–100 method.
- Do not use OpenAI. Use a free hosted AI service.
- Replace OpenRouter with the free Gemini service.
- Always return a usable request when the AI fails.
- Keep the screen as a standalone browser widget, with a small Next.js/Tailwind
  demo website.
- Show the clarification summary once, show the requester contact only once in
  that part, and add labels explaining the priority bands.
- Show and allow edits to each extracted field, and accept those values together
  with the priority band.
- Originally leave the provided Word documents unchanged; later update all
  three to match the editable review flow.
- Summarise each phase and get confirmation before the next phase.
- Keep the PMO approval gate. Nothing is sent to Clarity automatically.

## What changed from the Claude journal

- Claude's open middle-score gap is now covered by temporary rules that ask for
  PMO confirmation.
- Claude's five features and replacement scoring formula stayed in place.
- The real Clarity fields, objective list, baseline measures, rating definitions
  and contact source are still open.
- The AI service changed from OpenRouter Gemma to Gemini 3.5 Flash-Lite at your
  direction.

## Gemini checks

The Gemini key is stored in `backend/.env`. This journal does not show the key.

| Check | Result |
|---|---|
| Connection check | Passed with Gemini 3.5 Flash-Lite in about 1.4 seconds. |
| Health page | Shows Gemini configured with Gemini 3.5 Flash-Lite. |
| Complete sample | AI only; P2; complete; no warnings; about 3.4 seconds. |
| Incomplete sample | Mix of AI and backup rules; P4; missing information; backup rules filled the finance confidence value. |
| Ambiguous sample | Mix of AI and backup rules; P4; missing information; backup rules filled the finance confidence value; about 33 seconds. |
| Live request sample | Returned a successful response using the AI. |
| Backend tests | 55 passed. |
| Technical documentation and field list | Regenerated. |
| Demo build | Passed after copying the widget files. |

The ambiguous sample took about 33 seconds, but it finished successfully and did
not produce an AI warning.

## Screen cleanup

The result screen was made quieter and easier to follow:

- **One Clarifications block.** Missing and unclear items share one card. It
  shows a short count, readable field names, the question and the reason. The
  separate missing-field chips and follow-up list are gone.
- **One contact line.** The requester's name, email and phone appear once at the
  bottom of the Clarifications block, and only when contact details exist. The
  repeated “Contact” line on every item was removed.
- **Clearer priority panel.** The panel shows the next step, the reason and a
  single confirmation/rank line. An expandable **What do the tiers mean?** guide
  explains P1–Drop and highlights the selected band. The band badge also shows
  the meaning on hover.
- **Less duplication.** The duplicate completeness badge was removed from the
  header. The Clarifications block now sits before the objective, money and
  resource details.
- **Checks.** The widget files passed code checks. The copy step and full demo
  build passed. A quick screen test showed 3 clarification rows and exactly 1
  follow-up contact line, with no repeated contact text.

## Editable extracted values

The review step now uses the extracted fields themselves, not a read-only
summary:

- **Every field is visible.** The result starts with an Extracted values card.
  It shows the demand name, description, sponsor, business unit, request type,
  requested start and end dates, currency, fiscal period, capex, opex and
  benefit.
- **Corrections are allowed.** Each of those fields is an input. Resource lines
  show role, minimum and maximum FTE, and minimum and maximum weeks. The PMO can
  add or remove a line.
- **Mistakes are caught.** The screen refuses a blank name or description, a
  three-letter currency that is not three letters, an end date before the start
  date, a blank resource role, and reversed FTE or week ranges.
- **One acceptance action.** The PMO review panel now has one button, **Accept
  values & tier**. It sends the analyst name, chosen band, note and all reviewed
  values together. The server records `values_corrected` when something changed
  or `values_confirmed` when it did not, then records `pmo_approved`. It rechecks
  missing information after the corrections.
- **The result is final.** After acceptance the fields become read-only, the
  status says **Accepted (mock)**, and nothing is sent to Clarity. In local demo
  mode the edits stay in the browser.
- **Checks.** 55 backend tests pass, including a no-change acceptance and a
  corrected-values acceptance. The widget files passed code checks, and the
  Next.js production build passed after syncing the component.
- **Word documents.** The PRD, Process Map and Claude journal were updated to
  describe the same editable review step and combined acceptance.

## Accept button follow-up

The Accept button was not failing in the widget. The API server still running on
port 8000 had been started before the reviewed-values change, so it rejected the
new `confirmed_values` field with `422 Extra inputs are not permitted`.

The old process was stopped and the current backend was started on port 8000.
A live browser test then parsed a sample, entered an analyst name, clicked
**Accept values & tier**, and received the expected result: status **Accepted
(mock)**, read-only fields, and audit actions `values_confirmed` then
`pmo_approved`.

The widget now adds a clear hint when it sees that specific stale-server error,
so an old API process is easier to recognise. The component was re-synced to the
demo website and the production build passed.

## Open PRD items made configurable

The technical side of the open items is now finished without inventing business
answers. Defaults stay clearly labelled, and each confirmation is a data or
setting change:

- **Clarity schema.** `CLARITY_SCHEMA_SOURCE=clarity` with
  `CLARITY_SCHEMA_PATH` loads a confirmed JSON Schema. Payload metadata, `/health`
  and the schema endpoint report the active source instead of always saying mock.
- **Mid-range and P1 rules.** `scoring_rubric.json` now drives the mid-range
  rules and the P1 policy. The mid-range band is split into P4 Backlog for
  scores from 2.25 to less than 3.0 and Defer for scores from 1.5 to less than
  2.25. Confirming either changes the result from flagged provisional/proxy to a
  confirmed rule. A parse request can also carry `portfolio_rank` and
  `portfolio_size` to apply the real P1 rank rule.
- **Rating definitions.** The 1–5 anchor definitions live in the rubric and are
  passed to the model prompt instead of being hardcoded in the prompt text.
- **Baseline metrics and status.** A new `baseline_metrics.json` records the PRD
  success metrics and pilot plan with placeholder status. Strategic objectives,
  rubric and baseline files all carry `status` metadata.
- **Visibility.** `GET /api/v1/meta/open-items` lists each open item, whether it
  is resolved, and how to confirm it; `/health` shows resolved/total counts.
- **Checks.** 65 backend tests passed, including the new confirmation,
  portfolio-rank, Backlog/Defer split and schema-override tests. Contracts were
  regenerated and the Next.js demo build passed.

## Business confirmation of the PRD items

You confirmed all open items are done. The confirmed state is recorded in the
reference data and served by the API:

- **Clarity schema.** The confirmed v1 schema is
  `backend/app/data/clarity_demand_schema.confirmed.json`. It is the default
  (`CLARITY_SCHEMA_SOURCE=clarity`), and payloads report
  `meta.schema_source: "clarity"`. Setting source to `mock` keeps the generated
  development mock available and marks that item open again.
- **Reference data.** `strategic_objectives.json`, `scoring_rubric.json`
  (including rating definitions, mid-range rules and P1 policy) and
  `baseline_metrics.json` all carry `status: "confirmed"`, `confirmed_by` and
  `confirmed_at`. Mid-range and P1 results now use `basis: "rule"`.
- **Baselines.** The measurement plan is confirmed; numeric baselines are
  recorded at pilot start as the PRD specifies.
- **Status.** `GET /api/v1/meta/open-items` reports `ready: true`, 6 of 6
  resolved. `/health` reports `schema_source: "clarity"` and
  `open_items_ready: true`.
- **Checks.** 67 backend tests passed; contracts were regenerated and the
  Next.js demo build passed.

## Review gate, calibration, Clarity mapping and portfolio ranking

Implemented improvements 1–5 and updated the associated artefacts:

1. **User stories and traceability.** Added `docs/user-stories.md` with
   personas (requester, PMO analyst, PMO lead/governance, platform admin),
   Given/When/Then acceptance criteria, negative paths and a story → API/UI →
   test traceability matrix. Added `docs/tier-truth-table.md` with the full
   rating-combination coverage summary.
2. **Completeness hard gate and waivers.** Approval now returns HTTP 409
   `required_fields_missing` while required fields are missing (even if a
   waiver is supplied) and records `approval_blocked` without changing review
   state. Remaining ambiguous/unconfirmed follow-up items require
   `waiver_reason` (HTTP 409 `waiver_required` otherwise) and are recorded as
   `approval_with_waiver` with `review.waiver_applied` / `waiver_reason`.
3. **Clarity field mapping and sandbox fixture.** Added
   `backend/app/data/clarity_field_mapping.json` (field IDs, target names,
   request-type/tier lookup codes, resource mapping, date/currency/fiscal
   format rules), `GET /api/v1/meta/clarity-mapping`,
   `POST /api/v1/intake/{demand_id}/clarity-validation` (dry run, never
   submits), a CLI validator (`backend/scripts/validate_clarity_mapping.py`)
   and `backend/samples/clarity_sandbox_import.json` covering every target.
4. **Tier truth table and override capture.** Added 729-combination truth-table
   tests in `backend/tests/test_scorer.py`. Approval accepts optional
   `ratings` edits (recomputing `priority_score`); tier changes require
   `override_reason_code` and store `tier_decision` (recommended/confirmed
   tier, reason code, note, `ratings_corrected`, corrected fields).
   `GET /api/v1/meta/calibration-report` aggregates reviewed counts, match
   rate, override reasons, disagreements, rating corrections and waivers.
5. **Portfolio batch ranking.** Added `POST /api/v1/intake/portfolio-rank` with
   deterministic tie-breaks (score desc, effort asc, impact desc, urgency desc,
   created earlier, demand ID asc), top-fraction P1 assignment, and stored
   `portfolio_rank` / `portfolio_size` / `portfolio_percentile` plus
   `portfolio_ranked` audit entries. Parsing/fallback behaviour is unchanged.

**Widget and artefacts.** The web component approval form now captures waiver
and override reasons, blocks local demo approval consistently with the API,
and displays waiver/override/rating-correction state after acceptance. The
component was synced to `frontend/public/ai-demand-intake`, contracts were
regenerated, and READMEs, samples docs and the journal were updated.

**Checks.** 72 backend tests passed, `node --check` passed for the component
files, the Clarity fixture check passed (17 targets), and the Next.js demo
build passed.

## PRD, Process Map, Word journal and README updated (Dec 23, 2026)

All day's updates were propagated to the business documents and README:

- **PRD.** Status changed to Confirmed v1, updated Dec 23, 2026. Features 2, 4
  and 5 now describe the hard completeness gate, waiver reason, six-tier split
  (P4 Backlog, Defer, Drop), confirmed mid-range and P1 policies, override
  reason code, calibration reporting, portfolio batch ranking and Clarity
  dry-run mapping validation. The out-of-scope wording clarifies that the v1
  batch rank only orders a supplied set, and the open-items paragraph records
  that all previously open business items are confirmed for v1.
- **Process Map.** Updated Dec 23, 2026. The narrative and tier table now show
  six tiers and the confirmed thresholds, the review-gate and waiver rules,
  override reason code, batch ranking and dry-run validation. The embedded
  flow diagram was regenerated (`P1–P4 · Defer · Drop`, dry-run validation,
  mock-only submission and review-gate notes). A table records the v1 updates.
- **Word journal.** Updated Dec 23, 2026. Row 9 is marked accepted/confirmed
  with the final policy, the closing note records that all open items are
  confirmed, and a new "Updates Completed (Dec 23, 2026)" section summarises
  the implementation and verification.
- **README.** Added the Dec 23 update note, links to the updated Word
  documents, and the 72-test verification status.
- **Checks.** All three `.docx` files re-open cleanly and pass zip integrity
  checks; the regenerated process-map image is embedded; 72 backend tests pass;
  the Next.js production build passes.

## Where things stand

The server, browser widget, demo website, screen cleanup, editable review, the
three Word documents, the open PRD items and improvements 1–5 are complete for
v1. The PRD, Process Map, Word journal and README were updated on Dec 23, 2026
to match the implementation.

1. The confirmed v1 Clarity schema and reference data are in place; supply a
   newer schema or updated reference data if the target Clarity instance changes.
2. The pilot trial described in the PRD is still planned for 100 requests for
   field extraction and 50 requests for priority checks when labelled data is
   available; numeric baselines are recorded at pilot start.
