/* <ai-demand-intake> — standalone web component for the AI Demand Intake plug-in. */

import { CSS } from "./demand-intake.styles.js";
import {
  DEMO_PAYLOAD,
  SAMPLES,
  TIER_GUIDE,
  TIER_LABELS,
  TIER_OPTIONS,
  esc,
  pct,
} from "./demand-intake.samples.js";

const TIER_ACTIONS = {
  P1: "Start immediately; pause lower-priority work if needed.",
  P2: "Schedule into the very next sprint or work cycle.",
  P3: "Add to the formal roadmap; break into smaller phases.",
  P4: "Place in the backlog; review quarterly.",
  DEFER: "Defer; revisit when capacity or priorities change.",
  DROP: "Decline the request and document the rationale.",
};

const BASIS_LABELS = {
  rule: "Confirmed rule",
  provisional_score_band: "Provisional score band",
  single_request_proxy: "Single-request P1 proxy",
};

const OVERRIDE_REASON_LABELS = {
  missing_context: "Missing context",
  strategic_priority: "Strategic priority",
  capacity_change: "Capacity change",
  risk_compliance: "Risk / compliance",
  data_quality: "Data quality",
  other: "Other",
};

const STATUS_LABELS = {
  pending_pmo_review: "Pending PMO review",
  approved: "Accepted (mock)",
  returned_for_correction: "Returned for correction",
};

const REQUEST_TYPE_LABELS = {
  new_capability: "New capability",
  enhancement: "Enhancement",
  compliance: "Compliance",
  infrastructure: "Infrastructure",
  research: "Research",
  other: "Other",
};

const setNested = (target, path, value) => {
  const parts = path.split(".");
  let current = target;
  parts.slice(0, -1).forEach((part) => {
    const key = /^\d+$/.test(part) ? Number(part) : part;
    current = current[key];
  });
  const last = parts[parts.length - 1];
  current[/^\d+$/.test(last) ? Number(last) : last] = value;
};

const fmtDateTime = (value) => {
  if (!value) return "—";
  const parsed = new Date(value);
  if (Number.isNaN(parsed.getTime())) return String(value);
  return parsed.toLocaleString("en-US", {
    year: "numeric",
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  });
};

const tierClass = (tier) => `tier-${String(tier || "drop").toLowerCase()}`;

const FIELD_LABELS = {
  name: "Demand name",
  sponsor: "Sponsor",
  business_unit: "Business unit",
  description: "Description",
  requested_start_date: "Requested start date",
  requested_end_date: "Requested end date",
  "financial_forecast.amount": "Financial forecast",
  resources: "Resource requirements",
  "resources.confirmed": "Resource confirmation",
  strategic_objectives: "Strategic alignment",
  "requester.contact": "Requester contact",
};

const fieldLabel = (field) =>
  FIELD_LABELS[field] || String(field || "").replace(/[._]/g, " ");

async function readError(response) {
  try {
    const data = await response.json();
    if (typeof data.detail === "string") return data.detail;
    if (Array.isArray(data.detail)) {
      return data.detail
        .map((item) => item.msg || JSON.stringify(item))
        .join("; ");
    }
    if (data.detail && typeof data.detail === "object") {
      if (typeof data.detail.message === "string") {
        let message = data.detail.message;
        if (Array.isArray(data.detail.missing_fields) && data.detail.missing_fields.length) {
          message += ` Missing: ${data.detail.missing_fields.map(fieldLabel).join(", ")}.`;
        }
        return message;
      }
      return JSON.stringify(data.detail);
    }
    return JSON.stringify(data);
  } catch {
    return `Request failed with HTTP ${response.status}.`;
  }
}

export class DemandIntake extends HTMLElement {
  static get observedAttributes() {
    return ["api-base", "demo"];
  }

  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this.payload = null;
    this.error = null;
    this.notice = null;
    this.health = null;
    this.busy = false;
    this.localDemo = false;
    this.draft = null;
    this.draftDemandId = null;
    this._bound = false;
  }

  get apiBase() {
    const raw = (this.getAttribute("api-base") || "http://localhost:8000").trim();
    return raw
      .replace(/\/+$/, "")
      .replace(/\/api\/v1$/i, "")
      .replace(/\/+$/, "");
  }

  get apiPrefix() {
    return `${this.apiBase}/api/v1`;
  }

  connectedCallback() {
    if (!this._bound) {
      this.render();
      this.bind();
      this._bound = true;
    }
    this.checkHealth();
    if (this.hasAttribute("demo")) this.loadDemo();
  }

  attributeChangedCallback(name, oldValue, newValue) {
    if (oldValue === newValue) return;
    if (name === "demo") {
      if (newValue !== null && this._bound) this.loadDemo();
      return;
    }
    if (name !== "api-base" || !this._bound) return;
    this.health = null;
    this.checkHealth();
  }

  // -------------------------------------------------------------------------
  // Static shell
  // -------------------------------------------------------------------------

  render() {
    const samples = Object.entries(SAMPLES)
      .map(
        ([key, sample]) =>
          `<button class="ghost" data-sample="${key}" title="${esc(
            sample.text.slice(0, 120),
          )}…">${esc(
            key === "ambiguous"
              ? "Ambiguous one-liner"
              : `${key[0].toUpperCase()}${key.slice(1)} request`,
          )}</button>`,
      )
      .join("");

    this.shadowRoot.innerHTML = `
      <style>${CSS}</style>
      <div class="shell">
        <header class="hero">
          <div>
            <p class="eyebrow">AI Demand Intake</p>
            <h1>Turn a request into a Clarity-ready demand</h1>
            <p class="lede">
              Paste an email, chat thread or form note. The pipeline extracts the
              fields, scores impact, urgency and effort, checks completeness
              against the Clarity demand contract and lets the PMO analyst
              correct the extracted values and accept them with the tier.
            </p>
          </div>
          <div class="api-pill" id="api-pill" title="Checking the backend…">
            <span class="dot"></span>
            <span id="api-text">Checking API…</span>
          </div>
        </header>

        <div class="grid">
          <section class="card" aria-label="Request input">
            <div class="card-head">
              <div>
                <p class="eyebrow">Input</p>
                <h2>Request text</h2>
              </div>
              <button class="ghost" data-action="demo">Load demo payload</button>
            </div>

            <div class="samples" aria-label="Sample requests">${samples}</div>

            <label class="field" style="margin-top: 14px;">
              <span>Request</span>
              <textarea data-ref="text" placeholder="Paste the request here. Include the requester, sponsor, dates, budget, expected benefit, resources and any risk or deadline."></textarea>
            </label>

            <div class="field-row">
              <label class="field">
                <span>Requester name</span>
                <input data-ref="name" placeholder="e.g. Dana Whitfield" autocomplete="name" />
              </label>
              <label class="field">
                <span>Requester email</span>
                <input data-ref="email" type="email" placeholder="e.g. dana@example.com" autocomplete="email" />
              </label>
            </div>

            <div class="field-row">
              <label class="field">
                <span>Business unit</span>
                <input data-ref="business-unit" placeholder="e.g. Customer Operations" />
              </label>
              <label class="field">
                <span>Phone (optional)</span>
                <input data-ref="phone" placeholder="e.g. +1 555 0100" autocomplete="tel" />
              </label>
            </div>

            <div class="actions">
              <button class="primary" data-action="analyze">Analyze request</button>
              <button class="ghost" data-action="clear">Clear</button>
              <span class="hint" id="input-hint">Cmd/Ctrl + Enter to analyze.</span>
            </div>
          </section>

          <section class="card" aria-label="Clarity payload">
            <div class="card-head">
              <div>
                <p class="eyebrow">Output</p>
                <h2>Clarity payload</h2>
              </div>
              <span class="chip" id="source-chip">awaiting input</span>
            </div>
            <div id="results" class="results" aria-live="polite"></div>
          </section>
        </div>
      </div>
    `;

    this.renderResults();
  }

  bind() {
    this.shadowRoot.addEventListener("click", (event) => {
      const button = event.target.closest("[data-action], [data-sample]");
      if (!button) return;

      if (button.dataset.sample) {
        this.loadSample(button.dataset.sample);
        return;
      }

      switch (button.dataset.action) {
        case "analyze":
        case "retry":
          this.analyze();
          break;
        case "demo":
        case "load-demo":
          this.loadDemo();
          break;
        case "clear":
          this.clear();
          break;
        case "copy":
          this.copyJson();
          break;
        case "download":
          this.downloadJson();
          break;
        case "approve":
          this.approve();
          break;
        case "add-resource":
          this.addResource();
          break;
        case "remove-resource":
          this.removeResource(Number(button.dataset.index));
          break;
        default:
          break;
      }
    });

    this.shadowRoot.addEventListener("input", (event) => {
      const field = event.target.closest("[data-edit]");
      if (field) this.updateDraft(field);
    });

    this.shadowRoot.addEventListener("change", (event) => {
      const field = event.target.closest("[data-edit]");
      if (field) this.updateDraft(field);
    });

    const textarea = this.shadowRoot.querySelector('[data-ref="text"]');
    if (textarea) {
      textarea.addEventListener("keydown", (event) => {
        if (event.key === "Enter" && (event.metaKey || event.ctrlKey)) {
          event.preventDefault();
          this.analyze();
        }
      });
    }
  }

  // -------------------------------------------------------------------------
  // Analyst field edits
  // -------------------------------------------------------------------------

  buildDraft(demand) {
    const financial = demand.financial_forecast;
    return {
      name: demand.name || "",
      description: demand.description || "",
      sponsor: demand.sponsor || "",
      business_unit: demand.business_unit || "",
      request_type: demand.request_type || "other",
      requested_start_date: demand.requested_start_date || "",
      requested_end_date: demand.requested_end_date || "",
      financial_forecast: {
        currency: financial.currency || "USD",
        fiscal_period: financial.fiscal_period || "",
        capex: financial.capex ?? 0,
        opex: financial.opex ?? 0,
        benefit: financial.benefit ?? "",
        confidence: financial.confidence ?? 0,
      },
      resources: (demand.resources || []).map((resource) => ({
        role: resource.role || "",
        fte_min: resource.fte_min ?? 0,
        fte_max: resource.fte_max ?? 0,
        duration_weeks_min: resource.duration_weeks_min ?? 0,
        duration_weeks_max: resource.duration_weeks_max ?? 0,
        confidence: resource.confidence ?? 0,
      })),
    };
  }

  ensureDraft(demand, demandId) {
    if (!this.draft || this.draftDemandId !== demandId) {
      this.draft = this.buildDraft(demand);
      this.draftDemandId = demandId;
    }
    return this.draft;
  }

  updateDraft(field) {
    if (!this.draft) return;
    const path = field.dataset.edit;
    if (!path) return;
    const value =
      field.type === "number"
        ? field.value === ""
          ? null
          : Number(field.value)
        : field.value;
    setNested(this.draft, path, value);
  }

  addResource() {
    if (!this.draft) return;
    this.draft.resources.push({
      role: "",
      fte_min: 1,
      fte_max: 1,
      duration_weeks_min: 1,
      duration_weeks_max: 1,
      confidence: 0,
    });
    this.renderResults();
  }

  removeResource(index) {
    if (!this.draft || Number.isNaN(index)) return;
    this.draft.resources.splice(index, 1);
    this.renderResults();
  }

  collectDraftEdits(errorField) {
    const draft = this.draft;
    if (!draft) return null;

    if (!draft.name.trim()) {
      if (errorField) errorField.textContent = "Demand name is required.";
      return null;
    }
    if (!draft.description.trim()) {
      if (errorField) errorField.textContent = "Description is required.";
      return null;
    }
    if (
      draft.requested_start_date &&
      draft.requested_end_date &&
      draft.requested_end_date < draft.requested_start_date
    ) {
      if (errorField) {
        errorField.textContent = "Requested end date must be after the start date.";
      }
      return null;
    }

    const currency = (draft.financial_forecast.currency || "USD")
      .trim()
      .toUpperCase();
    if (currency.length !== 3) {
      if (errorField) errorField.textContent = "Currency must be a 3-letter code.";
      return null;
    }

    const resources = draft.resources.map((resource, index) => {
      const role = String(resource.role || "").trim();
      const fteMin = Number(resource.fte_min) || 0;
      const fteMax = Number(resource.fte_max) || 0;
      const weeksMin = Number(resource.duration_weeks_min) || 0;
      const weeksMax = Number(resource.duration_weeks_max) || 0;
      if (!role) {
        if (errorField) {
          errorField.textContent = `Resource line ${index + 1} needs a role.`;
        }
        return null;
      }
      if (fteMax < fteMin) {
        if (errorField) {
          errorField.textContent = `Resource line ${index + 1} has a maximum FTE below its minimum.`;
        }
        return null;
      }
      if (weeksMax < weeksMin) {
        if (errorField) {
          errorField.textContent = `Resource line ${index + 1} has a maximum duration below its minimum.`;
        }
        return null;
      }
      return {
        role,
        fte_min: fteMin,
        fte_max: fteMax,
        duration_weeks_min: weeksMin,
        duration_weeks_max: weeksMax,
        confidence: Number(resource.confidence) || 0,
        unconfirmed: false,
      };
    });

    if (resources.some((resource) => resource === null)) return null;

    return {
      name: draft.name.trim(),
      description: draft.description.trim(),
      sponsor: draft.sponsor.trim() || null,
      business_unit: draft.business_unit.trim() || null,
      request_type: draft.request_type,
      requested_start_date: draft.requested_start_date || null,
      requested_end_date: draft.requested_end_date || null,
      financial_forecast: {
        currency,
        fiscal_period: draft.financial_forecast.fiscal_period.trim() || null,
        capex: Number(draft.financial_forecast.capex) || 0,
        opex: Number(draft.financial_forecast.opex) || 0,
        benefit:
          draft.financial_forecast.benefit === "" ||
          draft.financial_forecast.benefit === null
            ? null
            : Number(draft.financial_forecast.benefit) || 0,
      },
      resources,
    };
  }

  // -------------------------------------------------------------------------
  // Input helpers
  // -------------------------------------------------------------------------

  value(ref) {
    const field = this.shadowRoot.querySelector(`[data-ref="${ref}"]`);
    return field ? field.value.trim() : "";
  }

  setValue(ref, value) {
    const field = this.shadowRoot.querySelector(`[data-ref="${ref}"]`);
    if (field) field.value = value ?? "";
  }

  setInputHint(message) {
    const hint = this.shadowRoot.getElementById("input-hint");
    if (hint) hint.textContent = message;
  }

  fillSample(key) {
    const sample = SAMPLES[key];
    if (!sample) return;
    this.setValue("text", sample.text);
    this.setValue("name", sample.requester.name);
    this.setValue("email", sample.requester.email);
    this.setValue("phone", sample.requester.phone);
    this.setValue("business-unit", sample.requester.business_unit);
  }

  loadSample(key) {
    if (!SAMPLES[key]) return;
    this.fillSample(key);
    this.payload = null;
    this.error = null;
    this.notice = null;
    this.localDemo = false;
    this.draft = null;
    this.draftDemandId = null;
    this.setInputHint(
      `Loaded the ${key} sample. Press Analyze request to run the pipeline.`,
    );
    this.renderResults();
  }

  loadDemo() {
    this.fillSample("complete");
    this.payload = JSON.parse(JSON.stringify(DEMO_PAYLOAD));
    this.draft = null;
    this.draftDemandId = null;
    this.error = null;
    this.localDemo = true;
    this.notice = {
      tone: "ok",
      text: "Demo payload loaded in the browser. No API call was made and nothing was submitted to Clarity.",
    };
    this.setInputHint(
      "Demo payload is local. Press Analyze request to run the live pipeline.",
    );
    this.renderResults();
  }

  clear() {
    if (this.busy) return;
    ["text", "name", "email", "phone", "business-unit"].forEach((ref) =>
      this.setValue(ref, ""),
    );
    this.payload = null;
    this.error = null;
    this.notice = null;
    this.localDemo = false;
    this.draft = null;
    this.draftDemandId = null;
    this.setInputHint("Cmd/Ctrl + Enter to analyze.");
    this.renderResults();
  }

  buildRequest() {
    const rawText = this.value("text");
    if (!rawText) {
      this.setInputHint("Paste a request first, or load a sample.");
      return null;
    }

    const requester = {};
    const name = this.value("name");
    const email = this.value("email");
    const phone = this.value("phone");
    const businessUnit = this.value("business-unit");
    if (name) requester.name = name;
    if (email) requester.email = email;
    if (phone) requester.phone = phone;
    if (businessUnit) requester.business_unit = businessUnit;

    return {
      raw_text: rawText,
      requester: Object.keys(requester).length ? requester : null,
      source_channel: "paste",
    };
  }

  // -------------------------------------------------------------------------
  // API actions
  // -------------------------------------------------------------------------

  async checkHealth() {
    this.updateApiPill("checking");
    try {
      const response = await fetch(`${this.apiBase}/health`, {
        cache: "no-store",
      });
      if (!response.ok) throw new Error(`HTTP ${response.status}`);
      this.health = await response.json();
    } catch {
      this.health = null;
    }
    this.updateApiPill();
  }

  updateApiPill(state) {
    const pill = this.shadowRoot.getElementById("api-pill");
    const text = this.shadowRoot.getElementById("api-text");
    if (!pill || !text) return;

    if (state === "checking") {
      pill.classList.remove("online");
      text.textContent = "Checking API…";
      pill.title = `Checking ${this.apiBase}/health`;
      return;
    }

    if (!this.health) {
      pill.classList.remove("online");
      text.textContent = "API offline · demo mode";
      pill.title = `Could not reach ${this.apiBase}/health. The demo payload still works.`;
      return;
    }

    pill.classList.add("online");
    text.textContent = this.health.llm_configured
      ? "API online · Gemini"
      : "API online · fallback parser";
    pill.title = this.health.llm_configured
      ? `Model: ${this.health.model}`
      : "GEMINI_API_KEY is not configured; the deterministic fallback parser is in use.";
  }

  setParseBusy(busy) {
    this.busy = busy;
    const analyze = this.shadowRoot.querySelector('[data-action="analyze"]');
    if (analyze) {
      analyze.disabled = busy;
      analyze.textContent = busy ? "Analyzing…" : "Analyze request";
    }
    this.shadowRoot
      .querySelectorAll('[data-sample], [data-action="demo"], [data-action="clear"]')
      .forEach((button) => {
        button.disabled = busy;
      });
  }

  async analyze() {
    if (this.busy) return;
    const body = this.buildRequest();
    if (!body) return;

    this.error = null;
    this.notice = null;
    this.payload = null;
    this.localDemo = false;
    this.setParseBusy(true);
    this.setInputHint(`Sending the request to ${this.apiBase}…`);
    this.renderResults();

    const url = `${this.apiPrefix}/intake/parse`;
    try {
      const response = await fetch(url, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(body),
      });
      if (!response.ok) {
        throw new Error(`${await readError(response)} (POST ${url})`);
      }

      this.payload = await response.json();
      this.draft = null;
      this.draftDemandId = null;
      this.localDemo = false;
      this.notice = {
        tone: "ok",
        text: `Parsed with ${this.payload.meta.extraction_source} extraction in ${
          this.payload.meta.processing_ms ?? "?"
        } ms. Review and edit the extracted values, then accept them with the tier.`,
      };
      this.setInputHint(
        "Payload generated. Review and edit the extracted values, then accept them with the tier.",
      );
      this.dispatchEvent(
        new CustomEvent("demand-parsed", {
          detail: this.payload,
          bubbles: true,
          composed: true,
        }),
      );
    } catch (error) {
      this.payload = null;
      this.error =
        error instanceof TypeError
          ? `Could not reach the intake API at ${this.apiBase}. Start the backend or load the demo payload.`
          : error.message || "The request could not be parsed.";
      this.setInputHint("Request failed. See the output panel.");
      this.checkHealth();
    } finally {
      this.setParseBusy(false);
      this.renderResults();
    }
  }

  async approve() {
    if (this.busy || !this.payload) return;
    if (this.payload.review.status === "approved") return;

    const tierField = this.shadowRoot.querySelector('[data-ref="approve-tier"]');
    const nameField = this.shadowRoot.querySelector('[data-ref="approve-name"]');
    const notesField = this.shadowRoot.querySelector('[data-ref="approve-notes"]');
    const overrideReasonField = this.shadowRoot.querySelector(
      '[data-ref="approve-override-reason"]',
    );
    const waiverReasonField = this.shadowRoot.querySelector(
      '[data-ref="approve-waiver-reason"]',
    );
    const errorField = this.shadowRoot.querySelector('[data-ref="approve-error"]');
    const button = this.shadowRoot.querySelector('[data-action="approve"]');

    const name = nameField ? nameField.value.trim() : "";
    if (!name) {
      if (errorField) errorField.textContent = "Enter the analyst name first.";
      if (nameField) nameField.focus();
      return;
    }

    const recommendedTier = this.payload.clarity_demand.triage.tier;
    const selectedTier = tierField ? tierField.value : recommendedTier;
    const notes = notesField ? notesField.value.trim() : "";
    const overrideReason = overrideReasonField ? overrideReasonField.value : "";
    const waiverReason = waiverReasonField ? waiverReasonField.value.trim() : "";
    const edits = this.collectDraftEdits(errorField);
    if (!edits) return;

    if (selectedTier !== recommendedTier && !overrideReason) {
      if (errorField) {
        errorField.textContent = "Select an override reason code before changing the tier.";
      }
      if (overrideReasonField) overrideReasonField.focus();
      return;
    }

    if (this.localDemo) {
      const localResult = this.approveLocally({
        name,
        tier: selectedTier,
        recommendedTier,
        notes,
        edits,
        overrideReason,
        waiverReason,
      });
      if (localResult && localResult.error) {
        if (errorField) errorField.textContent = localResult.error;
        return;
      }
      this.draft = null;
      this.draftDemandId = null;
      this.renderResults();
      this.dispatchEvent(
        new CustomEvent("demand-approved", {
          detail: this.payload,
          bubbles: true,
          composed: true,
        }),
      );
      return;
    }

    if (button) {
      button.disabled = true;
      button.textContent = "Accepting…";
    }
    if (errorField) errorField.textContent = "";

    try {
      const demandId = this.payload.meta.demand_id;
      const response = await fetch(
        `${this.apiPrefix}/intake/${encodeURIComponent(demandId)}/approve`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            approved_by: name,
            confirmed_tier:
              selectedTier === recommendedTier ? null : selectedTier,
            override_reason_code:
              selectedTier === recommendedTier ? null : overrideReason || null,
            waiver_reason: waiverReason || null,
            confirmed_values: edits,
            notes: notes || null,
          }),
        },
      );
      if (!response.ok) {
        const detail = await readError(response);
        if (
          response.status === 422 &&
          /extra inputs are not permitted/i.test(detail)
        ) {
          throw new Error(
            `${detail}. The API server may be running an older version; restart it to load the reviewed-values approval contract.`,
          );
        }
        throw new Error(detail);
      }

      const result = await response.json();
      const refreshed = await fetch(
        `${this.apiPrefix}/intake/${encodeURIComponent(demandId)}`,
        { cache: "no-store" },
      );
      if (refreshed.ok) {
        this.payload = await refreshed.json();
      } else {
        this.payload.review = result.review;
        this.payload.clarity_demand.status = result.review.status;
      }
      this.draft = null;
      this.draftDemandId = null;

      this.notice = {
        tone: "ok",
        text:
          result.message ||
          "Values and tier accepted. This is a mock gate; nothing was submitted to Clarity.",
      };
      this.dispatchEvent(
        new CustomEvent("demand-approved", {
          detail: this.payload,
          bubbles: true,
          composed: true,
        }),
      );
      this.renderResults();
    } catch (error) {
      if (button) {
        button.disabled = false;
        button.textContent = "Accept values & tier";
      }
      if (errorField) {
        errorField.textContent =
          error instanceof TypeError
            ? `Could not reach ${this.apiBase}.`
            : error.message || "Acceptance failed.";
      }
    }
  }

  applyEditsToDemand(demand, edits) {
    const changed = [];
    [
      "name",
      "description",
      "sponsor",
      "business_unit",
      "request_type",
      "requested_start_date",
      "requested_end_date",
    ].forEach((field) => {
      if (demand[field] !== edits[field]) {
        demand[field] = edits[field];
        changed.push(field);
      }
    });

    const finance = demand.financial_forecast;
    ["currency", "fiscal_period", "capex", "opex", "benefit"].forEach((field) => {
      if (finance[field] !== edits.financial_forecast[field]) {
        finance[field] = edits.financial_forecast[field];
        changed.push(`financial_forecast.${field}`);
      }
    });
    finance.unconfirmed = false;

    const oldResources = demand.resources.map((resource) => ({
      role: resource.role,
      fte_min: resource.fte_min,
      fte_max: resource.fte_max,
      duration_weeks_min: resource.duration_weeks_min,
      duration_weeks_max: resource.duration_weeks_max,
      confidence: resource.confidence,
      unconfirmed: resource.unconfirmed,
    }));
    demand.resources = edits.resources.map((resource) => ({
      ...resource,
      unconfirmed: false,
    }));
    const resourcesChanged =
      oldResources.length !== demand.resources.length ||
      oldResources.some((resource, index) => {
        const next = demand.resources[index];
        return (
          resource.role !== next.role ||
          resource.fte_min !== next.fte_min ||
          resource.fte_max !== next.fte_max ||
          resource.duration_weeks_min !== next.duration_weeks_min ||
          resource.duration_weeks_max !== next.duration_weeks_max ||
          resource.confidence !== next.confidence ||
          resource.unconfirmed
        );
      });
    if (resourcesChanged) changed.push("resources");

    return changed;
  }

  refreshLocalCompleteness(demand) {
    const financial = demand.financial_forecast;
    const present = (field) => {
      switch (field) {
        case "name":
          return Boolean(demand.name);
        case "sponsor":
          return Boolean(demand.sponsor);
        case "business_unit":
          return Boolean(demand.business_unit);
        case "description":
          return Boolean(demand.description);
        case "requested_start_date":
          return Boolean(demand.requested_start_date);
        case "requested_end_date":
          return Boolean(demand.requested_end_date);
        case "financial_forecast.amount":
          return Boolean(financial.capex || financial.opex || financial.benefit);
        case "resources":
          return demand.resources.length > 0;
        case "resources.confirmed":
          return demand.resources.every((resource) => !resource.unconfirmed);
        case "strategic_objectives":
          return demand.strategic_objectives.length > 0;
        default:
          return false;
      }
    };

    const remaining = (demand.completeness.follow_up_brief || []).filter(
      (item) => !present(item.field),
    );
    demand.completeness.follow_up_brief = remaining;
    demand.completeness.missing_fields = remaining
      .filter((item) => !item.is_ambiguous)
      .map((item) => item.field);
    demand.completeness.is_complete = demand.completeness.missing_fields.length === 0;
    demand.completeness.flagged_to_analyst =
      remaining.length > 0 ||
      financial.unconfirmed ||
      demand.resources.some((resource) => resource.unconfirmed);
  }

  approveLocally({
    name,
    tier,
    recommendedTier,
    notes,
    edits,
    overrideReason,
    waiverReason,
  }) {
    const snapshot = JSON.stringify(this.payload);
    const now = new Date().toISOString();
    const demand = this.payload.clarity_demand;
    const changed = this.applyEditsToDemand(demand, edits);
    this.refreshLocalCompleteness(demand);
    const completeness = demand.completeness;

    if (completeness.missing_fields.length) {
      this.payload = JSON.parse(snapshot);
      return {
        error: `Cannot accept: required Clarity fields are still missing: ${completeness.missing_fields
          .map(fieldLabel)
          .join(", ")}.`,
      };
    }
    const remaining = completeness.follow_up_brief || [];
    if (remaining.length && !waiverReason) {
      this.payload = JSON.parse(snapshot);
      return {
        error: `A waiver reason is required for: ${remaining
          .map((item) => fieldLabel(item.field))
          .join(", ")}.`,
      };
    }
    if (tier !== recommendedTier && !overrideReason) {
      this.payload = JSON.parse(snapshot);
      return { error: "Select an override reason code before changing the tier." };
    }

    demand.audit_log.push({
      timestamp: now,
      actor: name,
      action: changed.length ? "values_corrected" : "values_confirmed",
      notes: changed.length
        ? `Analyst corrected: ${changed.join(", ")}.`
        : "Analyst confirmed the extracted values.",
    });

    const waiverApplied = remaining.length > 0;
    if (waiverApplied) {
      demand.audit_log.push({
        timestamp: now,
        actor: name,
        action: "approval_with_waiver",
        notes: `Analyst accepted remaining ambiguous/unconfirmed fields (${remaining
          .map((item) => item.field)
          .join(", ")}). Waiver reason: ${waiverReason}`,
      });
    }

    const triage = demand.triage;
    const overridden = tier !== recommendedTier;
    if (overridden) {
      triage.tier = tier;
      triage.tier_label = TIER_LABELS[tier] || tier;
      triage.required_action = TIER_ACTIONS[tier] || "";
      triage.basis = "rule";
      triage.rationale = `${triage.rationale || ""} Tier overridden by the PMO analyst.`.trim();
      demand.audit_log.push({
        timestamp: now,
        actor: name,
        action: "tier_overridden",
        notes: `Analyst set the tier to ${tier} from ${recommendedTier} (${overrideReason}).`,
      });
    }

    demand.tier_decision = {
      recommended_tier: recommendedTier,
      confirmed_tier: tier,
      overridden,
      override_reason_code: overridden ? overrideReason : null,
      note: notes || null,
      ratings_corrected: false,
      corrected_fields: changed,
      recorded_by: name,
      recorded_at: now,
    };

    triage.analyst_confirmation_required = false;
    this.payload.review = {
      status: "approved",
      required: true,
      approved_by: name,
      approved_at: now,
      notes: notes || null,
      waiver_applied: waiverApplied,
      waiver_reason: waiverApplied ? waiverReason : null,
    };
    demand.status = "approved";
    demand.audit_log.push({
      timestamp: now,
      actor: name,
      action: "pmo_approved",
      notes:
        "Extracted values and tier accepted in the local demo. Nothing was submitted to Clarity.",
    });
    this.notice = {
      tone: "ok",
      text: waiverApplied
        ? `Values and tier accepted in the local demo with waiver: ${waiverReason}. Nothing was sent to the backend or Clarity.`
        : "Values and tier accepted in the local demo. Nothing was sent to the backend or Clarity.",
    };
    return { ok: true };
  }

  async copyJson() {
    if (!this.payload) return;
    try {
      await navigator.clipboard.writeText(JSON.stringify(this.payload, null, 2));
      this.notice = { tone: "ok", text: "Payload JSON copied to the clipboard." };
    } catch {
      this.notice = {
        tone: "warn",
        text: "Clipboard access was blocked. Use Download JSON instead.",
      };
    }
    this.renderResults();
  }

  downloadJson() {
    if (!this.payload) return;
    const blob = new Blob([JSON.stringify(this.payload, null, 2)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `${this.payload.meta.demand_id || "demand-payload"}.json`;
    this.shadowRoot.appendChild(anchor);
    anchor.click();
    anchor.remove();
    URL.revokeObjectURL(url);
    this.notice = { tone: "ok", text: "Payload JSON downloaded." };
    this.renderResults();
  }

  // -------------------------------------------------------------------------
  // Results rendering
  // -------------------------------------------------------------------------

  renderResults() {
    const container = this.shadowRoot.getElementById("results");
    if (!container) return;

    const sourceChip = this.shadowRoot.getElementById("source-chip");
    if (sourceChip) {
      sourceChip.textContent = this.payload
        ? `${this.payload.meta.extraction_source} extraction`
        : "awaiting input";
      sourceChip.className = `chip ${
        this.payload && this.payload.meta.extraction_source === "llm"
          ? "chip-ok"
          : ""
      }`;
    }

    if (this.busy) {
      container.innerHTML = `
        <div class="empty">
          <div class="empty-icon">…</div>
          <h2>Analyzing request</h2>
          <p>Extracting fields, checking completeness and scoring the demand.</p>
        </div>
      `;
      return;
    }

    if (this.error) {
      container.innerHTML = this.renderError();
      return;
    }

    if (!this.payload) {
      container.innerHTML = `
        <div class="empty">
          <div class="empty-icon">◎</div>
          <h2>No payload yet</h2>
          <p>Load a sample or paste a request, then press <strong>Analyze request</strong>. If the backend is not running, load the demo payload to explore the contract.</p>
        </div>
      `;
      return;
    }

    container.innerHTML = this.renderPayload(this.payload);
  }

  renderError() {
    return `
      <div class="empty error">
        <div class="empty-icon">!</div>
        <h2>Could not generate the payload</h2>
        <p>${esc(this.error)}</p>
        <div class="actions">
          <button class="primary" data-action="retry">Try again</button>
          <button class="ghost" data-action="load-demo">Load demo payload</button>
        </div>
        <p class="muted">Backend: <code>cd backend &amp;&amp; .venv/bin/uvicorn app.main:app --reload --port 8000</code></p>
      </div>
    `;
  }

  renderPayload(payload) {
    const demand = payload.clarity_demand;
    const triage = demand.triage;
    const ratings = demand.ratings;
    const financial = demand.financial_forecast;
    const review = payload.review;
    const warnings = payload.meta.warnings || [];
    const isApproved = review.status === "approved";
    const score = Number(demand.priority_score);
    const draft = this.ensureDraft(demand, payload.meta.demand_id);
    const requestTypeOptions = Object.entries(REQUEST_TYPE_LABELS)
      .map(
        ([value, label]) =>
          `<option value="${value}" ${
            draft.request_type === value ? "selected" : ""
          }>${esc(label)}</option>`,
      )
      .join("");
    const disabled = isApproved ? "disabled" : "";

    const notice = this.notice
      ? `<p class="hint ${this.notice.tone === "warn" ? "warn" : "ok"}">${esc(
          this.notice.text,
        )}</p>`
      : "";

    const warningBlock = warnings.length
      ? `<div class="warnings"><strong>Pipeline warnings</strong>${warnings
          .map((warning) => `<span>${esc(warning)}</span>`)
          .join("")}</div>`
      : "";

    const tierMeaning =
      TIER_GUIDE.find((entry) => entry.tier === triage.tier)?.meaning || "";
    const badges = `
      <div class="badges">
        <span class="badge ${tierClass(triage.tier)}" title="${esc(
          tierMeaning,
        )}">${esc(triage.tier)} · ${esc(triage.tier_label)}</span>
        <span class="badge status">${esc(
          STATUS_LABELS[review.status] || review.status,
        )}</span>
      </div>
      <div class="json-actions">
        <button class="ghost" data-action="copy">Copy JSON</button>
        <button class="ghost" data-action="download">Download</button>
      </div>
    `;

    const ratingRows = [
      ["Impact", ratings.impact],
      ["Urgency", ratings.urgency],
      ["Effort", ratings.effort],
    ]
      .map(
        ([label, rating]) => `
          <div class="rating">
            <div class="rating-top"><span>${label}</span><span>${esc(
              rating.value,
            )} / 5</span></div>
            <div class="bar"><span style="width:${Math.min(
              100,
              Math.max(0, (Number(rating.value) / 5) * 100),
            )}%"></span></div>
            <p>${esc(rating.rationale)}</p>
          </div>
        `,
      )
      .join("");

    const objectiveChips = demand.strategic_objectives.length
      ? `<div class="chips">${demand.strategic_objectives
          .map(
            (objective) =>
              `<span class="chip" title="${esc(objective.rationale || "")}">${esc(
                objective.id,
              )} · ${esc(objective.name)} · ${pct(objective.confidence)}</span>`,
          )
          .join("")}</div>`
      : `<p class="muted">No strategic objective matched.</p>`;

    const resourceEditor = `
      <div class="resource-editor">
        ${
          draft.resources.length
            ? draft.resources
                .map(
                  (resource, index) => `
                    <div class="resource-row">
                      <label class="field field-role"><span>Role</span>
                        <input data-edit="resources.${index}.role" value="${esc(
                          resource.role,
                        )}" placeholder="e.g. Data engineer" ${disabled} />
                      </label>
                      <label class="field field-mini"><span>FTE min</span>
                        <input type="number" min="0" step="0.1" data-edit="resources.${index}.fte_min" value="${esc(
                          resource.fte_min,
                        )}" ${disabled} />
                      </label>
                      <label class="field field-mini"><span>FTE max</span>
                        <input type="number" min="0" step="0.1" data-edit="resources.${index}.fte_max" value="${esc(
                          resource.fte_max,
                        )}" ${disabled} />
                      </label>
                      <label class="field field-mini"><span>Weeks min</span>
                        <input type="number" min="0" step="1" data-edit="resources.${index}.duration_weeks_min" value="${esc(
                          resource.duration_weeks_min,
                        )}" ${disabled} />
                      </label>
                      <label class="field field-mini"><span>Weeks max</span>
                        <input type="number" min="0" step="1" data-edit="resources.${index}.duration_weeks_max" value="${esc(
                          resource.duration_weeks_max,
                        )}" ${disabled} />
                      </label>
                      <span class="resource-confidence">Confidence ${pct(
                        resource.confidence,
                      )}</span>
                      <button
                        class="ghost danger"
                        data-action="remove-resource"
                        data-index="${index}"
                        ${disabled}
                      >Remove</button>
                    </div>
                  `,
                )
                .join("")
            : `<p class="muted">No resource lines were captured. Add a line if the request needs people.</p>`
        }
        <button class="ghost" data-action="add-resource" ${disabled}>
          + Add resource line
        </button>
      </div>
    `;

    const clarificationItems = demand.completeness.follow_up_brief || [];
    const missingCount = clarificationItems.filter(
      (item) => !item.is_ambiguous,
    ).length;
    const ambiguousCount = clarificationItems.filter(
      (item) => item.is_ambiguous,
    ).length;
    const clarificationSummary = clarificationItems.length
      ? [
          missingCount ? `${missingCount} missing` : "",
          ambiguousCount ? `${ambiguousCount} to confirm` : "",
        ]
          .filter(Boolean)
          .join(" · ")
      : "All required Clarity fields are present.";
    const contactItem = clarificationItems.find(
      (item) => item.contact_available && item.requester,
    );
    const contactParts = contactItem
      ? [
          contactItem.requester.name,
          contactItem.requester.email,
          contactItem.requester.phone,
        ].filter(Boolean)
      : [];
    const contactLine =
      contactParts.length > 0
        ? `<p class="clarification-contact"><strong>Follow-up contact:</strong> ${esc(
            contactParts.join(" · "),
          )}</p>`
        : "";

    const clarificationRows = clarificationItems.length
      ? `<div class="clarifications">${clarificationItems
          .map(
            (item) => `
              <div class="clarification">
                <div class="clarification-head">
                  <strong>${esc(fieldLabel(item.field))}</strong>
                  <span class="chip ${
                    item.is_ambiguous ? "chip-warn" : "chip-danger"
                  }">${item.is_ambiguous ? "Confirm" : "Missing"}</span>
                </div>
                <p>${esc(item.question)}</p>
                ${item.reason ? `<p class="muted">${esc(item.reason)}</p>` : ""}
              </div>
            `,
          )
          .join("")}</div>`
      : `<p class="muted">No clarifications needed. All required Clarity fields are present.</p>`;

    const completenessState = demand.completeness.flagged_to_analyst
      ? "Flagged to analyst"
      : clarificationItems.length
        ? "Needs follow-up"
        : "Complete";

    const tierMeta = [
      triage.analyst_confirmation_required && !isApproved
        ? "PMO confirmation required"
        : "PMO confirmed",
      triage.portfolio_rank_required ? "portfolio rank required" : "",
    ]
      .filter(Boolean)
      .join(" · ");

    const tierGuide = `
      <details class="tier-guide">
        <summary>What do the tiers mean?</summary>
        <div class="tier-guide-list">
          ${TIER_GUIDE.map(
            (entry) => `
              <div class="tier-guide-item ${
                entry.tier === triage.tier ? "current" : ""
              }">
                <span class="tier-tag ${tierClass(entry.tier)}">${esc(
                  entry.tier,
                )}</span>
                <div>
                  <strong>${esc(entry.label)}</strong>
                  <p>${esc(entry.meaning)}</p>
                </div>
              </div>
            `,
          ).join("")}
        </div>
      </details>
    `;

    const decision = demand.tier_decision;
    const approvalBlock = isApproved
      ? `
        <div class="tier-note">
          <div class="tier-note-head">
            <span class="chip chip-ok">Accepted (mock)</span>
            <span class="muted">${esc(fmtDateTime(review.approved_at))}</span>
          </div>
          <p>Values and tier accepted by ${esc(review.approved_by || "an analyst")}. Nothing was submitted to Clarity.</p>
          ${review.notes ? `<p class="muted">Note: ${esc(review.notes)}</p>` : ""}
          ${review.waiver_applied ? `<p class="muted"><strong>Waiver applied:</strong> ${esc(review.waiver_reason || "No reason recorded")}</p>` : ""}
          ${
            decision && decision.overridden
              ? `<p class="muted"><strong>Tier override:</strong> ${esc(decision.recommended_tier)} → ${esc(
                  decision.confirmed_tier,
                )} (${esc(decision.override_reason_code || "no reason code")})</p>`
              : ""
          }
          ${
            decision && decision.ratings_corrected
              ? `<p class="muted">Ratings were corrected during review; priority score updated.</p>`
              : ""
          }
        </div>
      `
      : `
        <div class="approve-bar">
          <label>Tier
            <select data-ref="approve-tier">
              ${TIER_OPTIONS.map(
                (option) =>
                  `<option value="${option}" ${
                    option === triage.tier ? "selected" : ""
                  }>${option} — ${esc(TIER_LABELS[option])}</option>`,
              ).join("")}
            </select>
          </label>
          <label>Override reason
            <select data-ref="approve-override-reason">
              <option value="">Not overriding</option>
              ${Object.entries(OVERRIDE_REASON_LABELS)
                .map(
                  ([value, label]) =>
                    `<option value="${value}">${esc(label)}</option>`,
                )
                .join("")}
            </select>
          </label>
          <label>Waiver reason
            <input data-ref="approve-waiver-reason" placeholder="Required only for ambiguous items" />
          </label>
          <label>Analyst
            <input data-ref="approve-name" placeholder="Your name" />
          </label>
          <label>Note
            <input data-ref="approve-notes" placeholder="Optional note" />
          </label>
          <button class="primary" data-action="approve">Accept values &amp; tier</button>
          <span class="hint" data-ref="approve-error"></span>
        </div>
        <p class="muted">
          Missing required fields block acceptance. Ambiguous or unconfirmed fields need a waiver reason. Changing the recommended tier needs an override reason code. This records the reviewed values and tier in one audit entry; nothing is submitted to Clarity.
          ${
            this.localDemo
              ? " This is the local demo payload, so the change stays in the browser."
              : ""
          }
        </p>
      `;

    const extractedBlock = `
      <div class="block extracted-block">
        <div class="block-head">
          <div>
            <h3>Extracted values</h3>
            <p class="muted">Check every field. Corrections are recorded when you accept the values and the tier together.</p>
          </div>
          <span class="chip ${isApproved ? "chip-ok" : "chip-warn"}">${
            isApproved ? "Accepted" : "Needs review"
          }</span>
        </div>

        <div class="edit-grid">
          <label class="field field-wide"><span>Demand name</span>
            <input data-edit="name" value="${esc(
              draft.name,
            )}" placeholder="Demand name" ${disabled} />
          </label>
          <label class="field field-wide"><span>Description</span>
            <textarea rows="3" data-edit="description" placeholder="What is being asked for?" ${disabled}>${esc(
              draft.description,
            )}</textarea>
          </label>
          <label class="field"><span>Sponsor</span>
            <input data-edit="sponsor" value="${esc(
              draft.sponsor,
            )}" placeholder="Not confirmed" ${disabled} />
          </label>
          <label class="field"><span>Business unit</span>
            <input data-edit="business_unit" value="${esc(
              draft.business_unit,
            )}" placeholder="Not confirmed" ${disabled} />
          </label>
          <label class="field"><span>Request type</span>
            <select data-edit="request_type" ${disabled}>${requestTypeOptions}</select>
          </label>
          <label class="field"><span>Requested start</span>
            <input type="date" data-edit="requested_start_date" value="${esc(
              draft.requested_start_date,
            )}" ${disabled} />
          </label>
          <label class="field"><span>Requested end</span>
            <input type="date" data-edit="requested_end_date" value="${esc(
              draft.requested_end_date,
            )}" ${disabled} />
          </label>
        </div>

        <div class="subhead-row">
          <h4>Financial forecast</h4>
          <span class="muted">Forecast confidence ${pct(
            financial.confidence,
          )}</span>
        </div>
        <div class="edit-grid financial-grid">
          <label class="field"><span>Currency</span>
            <input data-edit="financial_forecast.currency" maxlength="3" value="${esc(
              draft.financial_forecast.currency,
            )}" placeholder="USD" ${disabled} />
          </label>
          <label class="field"><span>Fiscal period</span>
            <input data-edit="financial_forecast.fiscal_period" value="${esc(
              draft.financial_forecast.fiscal_period,
            )}" placeholder="e.g. FY2027-Q1" ${disabled} />
          </label>
          <label class="field"><span>Capex</span>
            <input type="number" min="0" step="1000" data-edit="financial_forecast.capex" value="${esc(
              draft.financial_forecast.capex,
            )}" ${disabled} />
          </label>
          <label class="field"><span>Opex</span>
            <input type="number" min="0" step="1000" data-edit="financial_forecast.opex" value="${esc(
              draft.financial_forecast.opex,
            )}" ${disabled} />
          </label>
          <label class="field"><span>Benefit</span>
            <input type="number" min="0" step="1000" data-edit="financial_forecast.benefit" value="${esc(
              draft.financial_forecast.benefit,
            )}" placeholder="Not quantified" ${disabled} />
          </label>
        </div>

        <div class="subhead-row">
          <h4>Resource lines</h4>
          <span class="chip">${draft.resources.length} line${
            draft.resources.length === 1 ? "" : "s"
          }</span>
        </div>
        ${resourceEditor}
      </div>
    `;

    const traceabilityRows = demand.traceability.length
      ? `<table>
          <thead><tr><th>Field</th><th>Method</th><th>Conf.</th><th>Source snippet</th></tr></thead>
          <tbody>
            ${demand.traceability
              .map(
                (entry) => `
                  <tr>
                    <td><code>${esc(entry.field)}</code></td>
                    <td>${esc(entry.method)}</td>
                    <td>${pct(entry.confidence)}</td>
                    <td><code>${esc(entry.source_snippet)}</code></td>
                  </tr>
                `,
              )
              .join("")}
          </tbody>
        </table>`
      : `<p class="muted">No traceability entries.</p>`;

    const auditItems = demand.audit_log.length
      ? `<ul class="audit">${demand.audit_log
          .map(
            (entry) => `
              <li>
                <span class="audit-time">${esc(fmtDateTime(entry.timestamp))}</span>
                · <strong>${esc(entry.action)}</strong> by ${esc(entry.actor)}
                ${entry.notes ? `<br><span class="muted">${esc(entry.notes)}</span>` : ""}
              </li>
            `,
          )
          .join("")}</ul>`
      : `<p class="muted">No audit entries.</p>`;

    return `
      <div class="result-head">
        <div>
          <p class="eyebrow">${esc(payload.meta.demand_id)} · ${esc(
            REQUEST_TYPE_LABELS[demand.request_type] || demand.request_type,
          )}</p>
          <h2>${esc(demand.name || "Untitled demand")}</h2>
          <p class="muted">Review the extracted values, correct anything that is wrong, then accept the values and tier together.</p>
        </div>
        <div>${badges}</div>
      </div>

      ${notice}
      ${warningBlock}

      ${extractedBlock}

      <div class="score-grid">
        <div class="score-main">
          <span class="score-label">Priority score</span>
          <strong class="score-value">${Number.isFinite(score) ? score.toFixed(2) : "—"}</strong>
          <span class="score-formula">(impact + urgency) / effort</span>
        </div>
        <div class="ratings">${ratingRows}</div>
      </div>

      <div class="tier-note">
        <div class="tier-note-head">
          <h3>Tier guidance</h3>
          <span class="chip ${
            triage.basis === "rule" ? "chip-ok" : "chip-warn"
          }">${esc(BASIS_LABELS[triage.basis] || triage.basis)}</span>
        </div>
        <p class="tier-action"><strong>Next step:</strong> ${esc(
          triage.required_action,
        )}</p>
        <p class="muted">${esc(triage.rationale || "No rationale provided.")}</p>
        <p class="tier-meta">${esc(tierMeta)}</p>
        ${tierGuide}
      </div>

      <div class="block clarifications-block">
        <div class="block-head">
          <div>
            <h3>Clarifications</h3>
            <p class="muted">${esc(clarificationSummary)}</p>
          </div>
          <span class="chip ${
            demand.completeness.flagged_to_analyst
              ? "chip-danger"
              : clarificationItems.length
                ? "chip-warn"
                : "chip-ok"
          }">${completenessState}</span>
        </div>
        ${clarificationRows}
        ${contactLine}
      </div>

      <div class="block">
        <div class="block-head"><h3>Strategic objectives</h3></div>
        ${objectiveChips}
      </div>

      <div class="block">
        <div class="block-head"><h3>PMO review gate</h3></div>
        ${approvalBlock}
      </div>

      <details>
        <summary>Traceability (${demand.traceability.length})</summary>
        ${traceabilityRows}
      </details>

      <details>
        <summary>Audit log (${demand.audit_log.length})</summary>
        ${auditItems}
      </details>

      <details>
        <summary>Raw JSON payload</summary>
        <pre>${esc(JSON.stringify(payload, null, 2))}</pre>
      </details>
    `;
  }
}

if (!customElements.get("ai-demand-intake")) {
  customElements.define("ai-demand-intake", DemandIntake);
}
