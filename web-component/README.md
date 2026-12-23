# AI Demand Intake — Web Component

A lightweight, dependency-free custom element that lets a requester submit a
natural-language demand and see the Clarity-ready payload the backend produces.
It is built with plain ES modules and shadow DOM; there is no build step.

```
web-component/
├── demand-intake.js          # <ai-demand-intake> custom element
├── demand-intake.samples.js  # sample requests, demo payload, formatters
├── demand-intake.styles.js   # shadow-DOM stylesheet
└── index.html                # standalone demo page
```

## Run the standalone demo

1. Start the backend from the repository root:

   ```bash
   cd backend
   .venv/bin/uvicorn app.main:app --reload --port 8000
   ```

2. Serve this folder (ES modules do not load from `file://`):

   ```bash
   python3 -m http.server 5500 --directory web-component
   ```

3. Open <http://localhost:5500>.

The API pill in the header shows whether the backend is reachable. If it is not,
use **Load demo payload** to explore the full payload contract without a running
API. Demo-mode acceptance stays in the browser and is clearly labelled as a mock.

## Embed it

```html
<script type="module" src="/path/to/demand-intake.js"></script>

<ai-demand-intake api-base="http://localhost:8000"></ai-demand-intake>
```

The element resolves its own imports relative to `demand-intake.js`, so copy all
three JavaScript files together. The backend allows cross-origin requests from
any origin in this v1.

### Attributes

| Attribute  | Default                  | Purpose                                              |
| ---------- | ------------------------ | ---------------------------------------------------- |
| `api-base` | `http://localhost:8000`  | Backend origin. A trailing `/api/v1` is accepted and stripped. |
| `demo`     | absent                   | Load the bundled demo payload immediately on connect. |

### Events

Both events bubble and are composed, so they cross the shadow boundary.

| Event             | Detail           | When                                      |
| ----------------- | ---------------- | ----------------------------------------- |
| `demand-parsed`   | full payload     | A live parse succeeds.                    |
| `demand-approved` | full payload     | The mock acceptance succeeds (API or demo). |

```js
const intake = document.querySelector("ai-demand-intake");
intake.addEventListener("demand-parsed", (event) => {
  console.log(event.detail.clarity_demand.triage);
});
```

## What the component shows

- An editable **Extracted values** card with the demand name, description,
  sponsor, business unit, request type, requested dates, financial forecast and
  resource lines. Resource lines can be added or removed. The PMO analyst can
  correct extracted values before acceptance.
- The priority score with the three rating rationales and bars.
- The recommended tier, its basis (`rule`, `provisional_score_band` or
  `single_request_proxy`), any confirmation or portfolio-ranking flags, and a
  collapsible tier guide explaining all tiers including P4 Backlog and Defer,
  with the selected tier highlighted.
- A consolidated Clarifications block, shown before the detail sections, listing
  missing and ambiguous fields with readable labels and the requester's
  follow-up contact shown once rather than per item.
- Strategic-objective matches, the financial forecast and the resource ask inside
  the editable card.
- Traceability, the immutable audit log and the raw JSON payload.
- Copy and download actions for the payload.
- A combined **Accept values & tier** form with the analyst name, tier override
  reason code, optional waiver reason and note. It sends the reviewed values
  with the tier in one request. Missing required fields block the local demo and
  live API (HTTP 409); ambiguous/unconfirmed items require a waiver reason;
  tier changes require an override reason code. Accepted values become
  read-only, and the result shows any waiver, override and rating correction.

## API calls

| Action           | Request                                          |
| ---------------- | ------------------------------------------------ |
| Health check     | `GET /health`                                    |
| Analyze request  | `POST /api/v1/intake/parse`                      |
| Accept payload   | `POST /api/v1/intake/{demand_id}/approve`        |
| Refresh payload  | `GET /api/v1/intake/{demand_id}`                 |

Requests use the contract documented in `backend/openapi.yaml`. The approval
request includes `confirmed_values` alongside `confirmed_tier`,
`override_reason_code` and `waiver_reason`, so the reviewed extracted values and
the tier are accepted in one action. It is a mock state transition recorded in
the audit log; nothing is submitted to CA Clarity. The demo payload reflects the
confirmed schema source and rule-based tier basis.

For Clarity import readiness, the backend also exposes
`GET /api/v1/meta/clarity-mapping` and
`POST /api/v1/intake/{demand_id}/clarity-validation` (dry run, never submits).
