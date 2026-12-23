/* Sample request texts, a demo payload and small formatting helpers. */

export const SAMPLES = {
  complete: {
    text: `Subject: Customer self-service portal

From: Dana Whitfield, Customer Operations
Sponsor: Priya Raman, Chief Customer Officer
Business unit: Customer Operations
Request type: New capability

We need a self-service portal so customers can update their details, track
requests and find answers without calling the contact centre. The portal should
integrate with the CRM and the billing platform.

Requested start: Q1 2027. Target go-live: Q2 2027.
Budget: USD 120k opex for build and USD 30k opex per year for run.
Expected benefit: USD 450k per year in reduced contact-centre effort.
Resources: two developers and one designer for three months; one business
analyst for six weeks.

This supports our customer experience and operational efficiency objectives.
Risk: the contact centre is at capacity and handle times are rising.`,
    requester: {
      name: "Dana Whitfield",
      email: "dana.whitfield@example.com",
      phone: "+1 555 0100",
      business_unit: "Customer Operations",
    },
  },
  incomplete: {
    text: `Subject: Reporting help

Hi team,

We need a few developers for a while to improve reporting. Not sure on budget
yet. This is probably a nice-to-have.

Thanks,
Sam`,
    requester: {
      name: "Sam",
      email: "sam@example.com",
      phone: "",
      business_unit: "",
    },
  },
  ambiguous: {
    text: "Can we do something with AI for the contact centre? Maybe a chatbot. Need it soon.",
    requester: { name: "", email: "", phone: "", business_unit: "" },
  },
};

export const DEMO_PAYLOAD = {
  schema_version: "1.0.0",
  meta: {
    demand_id: "DEM-2026-0001",
    created_at: "2026-12-07T09:30:00Z",
    schema_version: "1.0.0",
    schema_source: "mock",
    extraction_source: "fallback",
    model: null,
    pipeline_version: "1.0.0",
    processing_ms: 18,
    warnings: [
      "GEMINI_API_KEY is not configured; used the deterministic fallback parser.",
    ],
  },
  clarity_demand: {
    demand_id: "DEM-2026-0001",
    name: "Customer self-service portal",
    description:
      "We need a self-service portal so customers can update their details, track requests and find answers without calling the contact centre.",
    sponsor: "Priya Raman, Chief Customer Officer",
    business_unit: "Customer Operations",
    request_type: "new_capability",
    requested_start_date: "2027-01-01",
    requested_end_date: "2027-06-30",
    status: "pending_pmo_review",
    priority_score: 2.25,
    ratings: {
      impact: {
        value: 5,
        rationale:
          "Supports the customer experience and operational efficiency objectives, has a stated benefit of USD 450k per year and a named executive sponsor.",
      },
      urgency: {
        value: 4,
        rationale:
          "Target completion 2027-06-30 with a stated contact-centre capacity risk.",
      },
      effort: {
        value: 4,
        rationale:
          "About 45 FTE-weeks across two developers, one designer and one business analyst.",
      },
    },
    triage: {
      tier: "P4",
      tier_label: "Backlog",
      required_action: "Place in the backlog; review quarterly.",
      basis: "provisional_score_band",
      analyst_confirmation_required: true,
      portfolio_rank_required: false,
      rationale:
        "impact 5 (high), urgency 4, effort 4, score 2.25; tier P4 via provisional_score_band. A mid-range rating combination has no confirmed rule yet; this mapping is provisional and requires analyst confirmation.",
    },
    strategic_objectives: [
      {
        id: "SO-02",
        name: "Enhance customer and employee experience",
        confidence: 0.9,
        rationale: "Keyword overlap score 3.0.",
      },
      {
        id: "SO-01",
        name: "Improve operational efficiency",
        confidence: 0.75,
        rationale: "Keyword overlap score 2.0.",
      },
    ],
    financial_forecast: {
      currency: "USD",
      fiscal_period: "FY2027-Q2",
      capex: 0,
      opex: 150000,
      benefit: 450000,
      confidence: 0.8,
      unconfirmed: false,
    },
    resources: [
      {
        role: "Developer",
        fte_min: 2,
        fte_max: 2,
        duration_weeks_min: 13,
        duration_weeks_max: 13,
        confidence: 0.8,
        unconfirmed: false,
      },
      {
        role: "Designer",
        fte_min: 1,
        fte_max: 1,
        duration_weeks_min: 13,
        duration_weeks_max: 13,
        confidence: 0.8,
        unconfirmed: false,
      },
      {
        role: "Business Analyst",
        fte_min: 1,
        fte_max: 1,
        duration_weeks_min: 6,
        duration_weeks_max: 6,
        confidence: 0.8,
        unconfirmed: false,
      },
    ],
    completeness: {
      is_complete: true,
      missing_fields: [],
      follow_up_brief: [],
      flagged_to_analyst: false,
    },
    traceability: [
      {
        field: "name",
        source_snippet: "Subject: Customer self-service portal",
        start: 0,
        end: 37,
        method: "fallback",
        confidence: 0.8,
      },
      {
        field: "financial_forecast",
        source_snippet:
          "Budget: USD 120k opex for build and USD 30k opex per year for run.",
        start: 320,
        end: 389,
        method: "fallback",
        confidence: 0.8,
      },
      {
        field: "resources",
        source_snippet:
          "Resources: two developers and one designer for three months; one business analyst for six weeks.",
        start: 470,
        end: 570,
        method: "fallback",
        confidence: 0.8,
      },
    ],
    audit_log: [
      {
        timestamp: "2026-12-07T09:30:00Z",
        actor: "system",
        action: "request_received",
        notes: "Request received via email.",
      },
      {
        timestamp: "2026-12-07T09:30:00Z",
        actor: "system",
        action: "fields_extracted",
        notes: "Extraction source: fallback. Model: deterministic fallback.",
      },
      {
        timestamp: "2026-12-07T09:30:00Z",
        actor: "system",
        action: "completeness_checked",
        notes: "0 required field(s) missing; flagged_to_analyst=False.",
      },
      {
        timestamp: "2026-12-07T09:30:00Z",
        actor: "system",
        action: "priority_scored",
        notes: "Score 2.25; tier P4 (provisional_score_band).",
      },
      {
        timestamp: "2026-12-07T09:30:00Z",
        actor: "system",
        action: "payload_generated",
        notes:
          "Payload generated and held at the PMO review gate. Nothing was submitted to Clarity.",
      },
    ],
  },
  review: {
    status: "pending_pmo_review",
    required: true,
    approved_by: null,
    approved_at: null,
    notes: null,
  },
};

export const TIER_OPTIONS = ["P1", "P2", "P3", "P4", "DEFER", "DROP"];

export const TIER_LABELS = {
  P1: "Critical / Fast-Track",
  P2: "Quick Wins",
  P3: "Strategic / Planned",
  P4: "Backlog",
  DEFER: "Defer",
  DROP: "Drop / Reject",
};

export const TIER_GUIDE = [
  {
    tier: "P1",
    label: "Critical / Fast-Track",
    meaning: "High impact and urgent. Start now; pause lower-priority work.",
  },
  {
    tier: "P2",
    label: "Quick Wins",
    meaning: "High impact, low effort. Schedule into the next sprint or cycle.",
  },
  {
    tier: "P3",
    label: "Strategic / Planned",
    meaning: "High impact, high effort. Add to the roadmap in phases.",
  },
  {
    tier: "P4",
    label: "Backlog",
    meaning:
      "Low impact and low urgency, or a mid-range score from 2.25 to less than 3.0. Keep in the backlog and review quarterly.",
  },
  {
    tier: "DEFER",
    label: "Defer",
    meaning:
      "A lower mid-range score from 1.5 to less than 2.25. Revisit when capacity or priorities change.",
  },
  {
    tier: "DROP",
    label: "Drop / Reject",
    meaning: "Low impact, high effort, or a score below 1.5. Decline and record the rationale.",
  },
];

const ESCAPES = {
  "&": "&amp;",
  "<": "&lt;",
  ">": "&gt;",
  '"': "&quot;",
  "'": "&#39;",
};

export const esc = (value) =>
  String(value ?? "").replace(/[&<>"']/g, (character) => ESCAPES[character]);

export const pct = (value) => `${Math.round((Number(value) || 0) * 100)}%`;

export const fmtMoney = (value, currency = "USD") => {
  if (value === null || value === undefined) return "—";
  const number = Number(value);
  if (Number.isNaN(number)) return "—";
  try {
    return new Intl.NumberFormat("en-US", {
      style: "currency",
      currency: currency || "USD",
      maximumFractionDigits: 0,
    }).format(number);
  } catch {
    return `${currency || "USD"} ${number.toLocaleString()}`;
  }
};

export const fmtDate = (value) => {
  if (!value) return "—";
  const parsed = new Date(`${value}T00:00:00`);
  if (Number.isNaN(parsed.getTime())) return value;
  return parsed.toLocaleDateString("en-US", {
    year: "numeric",
    month: "short",
    day: "numeric",
  });
};
