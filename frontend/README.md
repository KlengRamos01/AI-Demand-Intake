# AI Demand Intake — Next.js Demo Host

A minimal Next.js 15 (App Router) + Tailwind demo that mounts the standalone
`<ai-demand-intake>` web component. The component is deliberately framework-free;
this app shows how to host it in a React/Next.js product surface.

## Run

```bash
cd frontend
npm install
npm run dev
```

Open <http://localhost:3000>. For live parsing, start the backend first:

```bash
cd backend
.venv/bin/uvicorn app.main:app --reload --port 8000
```

The backend enables CORS for any origin in v1. If the API is offline, the
component's **Load demo payload** button still shows the full contract in local
demo mode.

## Production build

```bash
npm run build
npm start
```

`predev` and `prebuild` run `scripts/sync-component.mjs`, which copies the three
component modules from `../web-component` into `public/ai-demand-intake/`. Edit
the component in `web-component/`, not in `public/`.

## API base URL

`NEXT_PUBLIC_API_BASE` overrides the default backend origin:

```bash
NEXT_PUBLIC_API_BASE=https://intake.example.com npm run build
```

The value is read at build time because it is passed to the client host. Use the
backend origin without `/api/v1`; a trailing `/api/v1` is accepted and stripped
so it cannot produce a doubled `/api/v1/api/v1/...` request.

## Structure

```
frontend/
├── app/
│   ├── globals.css        # Tailwind layers and page background
│   ├── layout.tsx
│   └── page.tsx           # Demo page and API docs link
├── components/
│   └── DemandIntakeHost.tsx  # Loads the module and mounts the element
├── public/ai-demand-intake/  # Synced component copy (generated)
├── scripts/
│   └── sync-component.mjs
├── next.config.mjs
├── postcss.config.mjs
├── tailwind.config.ts
└── tsconfig.json
```

## Notes

- The component uses shadow DOM and native ES modules; no React wrapper or build
  step is required inside the component.
- `DemandIntakeHost` appends a `<script type="module">` once and mounts a fresh
  `<ai-demand-intake api-base="...">` element.
- The hosted result view includes the editable Extracted values card, the
  consolidated Clarifications block and the collapsible tier guide covering
  P1–Drop with P4 Backlog split from Defer; all
  live in the synced component in `../web-component`.
- The PMO analyst can correct extracted fields and use **Accept values & tier**
  to send the reviewed values, chosen tier, optional override reason code,
  optional waiver reason and note together.
- Missing required fields block acceptance; ambiguous/unconfirmed items need a
  waiver reason; changing the recommended tier needs an override reason code.
  Accepted results display the waiver, override and rating-correction state.
- Acceptance is a mock PMO gate. Nothing is submitted to CA Clarity.
- The payload contract is documented in `backend/openapi.yaml`; the UI mirrors
  it but does not define it.
