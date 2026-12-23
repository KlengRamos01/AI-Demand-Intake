export const CSS = `
  :host {
    --adi-bg: #f5f7fb;
    --adi-card: #ffffff;
    --adi-ink: #101828;
    --adi-muted: #667085;
    --adi-line: #e4e7ec;
    --adi-accent: #4f46e5;
    --adi-accent-soft: #eef2ff;
    --adi-ok: #067647;
    --adi-ok-soft: #ecfdf3;
    --adi-warn: #b54708;
    --adi-warn-soft: #fffaeb;
    --adi-danger: #b42318;
    --adi-danger-soft: #fef3f2;
    --adi-radius: 16px;
    --adi-shadow: 0 10px 30px rgba(16, 24, 40, 0.08);
    display: block;
    box-sizing: border-box;
    padding: 24px;
    color: var(--adi-ink);
    background: var(--adi-bg);
    font-family: ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, sans-serif;
    font-size: 15px;
    line-height: 1.5;
  }

  *,
  *::before,
  *::after {
    box-sizing: border-box;
  }

  h1, h2, h3, p {
    margin: 0;
  }

  h1 {
    font-size: clamp(24px, 3vw, 34px);
    line-height: 1.15;
    letter-spacing: -0.03em;
    font-weight: 800;
  }

  h2 {
    font-size: 20px;
    line-height: 1.25;
    letter-spacing: -0.01em;
  }

  h3 {
    font-size: 15px;
    font-weight: 700;
  }

  .shell {
    max-width: 1400px;
    margin: 0 auto;
  }

  .hero {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 16px;
    margin-bottom: 20px;
  }

  .eyebrow {
    margin-bottom: 6px;
    color: var(--adi-accent);
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.16em;
    text-transform: uppercase;
  }

  .lede {
    max-width: 760px;
    margin-top: 8px;
    color: var(--adi-muted);
    font-size: 14px;
  }

  .api-pill {
    display: inline-flex;
    align-items: center;
    gap: 8px;
    flex-shrink: 0;
    padding: 8px 12px;
    border: 1px solid var(--adi-line);
    border-radius: 999px;
    background: var(--adi-card);
    color: var(--adi-muted);
    font-size: 12px;
    font-weight: 600;
  }

  .api-pill .dot {
    width: 8px;
    height: 8px;
    border-radius: 999px;
    background: #f79009;
  }

  .api-pill.online .dot {
    background: var(--adi-ok);
  }

  .grid {
    display: grid;
    grid-template-columns: minmax(0, 0.9fr) minmax(0, 1.1fr);
    gap: 20px;
    align-items: start;
  }

  .card {
    border: 1px solid var(--adi-line);
    border-radius: var(--adi-radius);
    background: var(--adi-card);
    box-shadow: var(--adi-shadow);
    padding: 20px;
  }

  .card-head,
  .block-head,
  .tier-note-head,
  .result-head {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    gap: 12px;
  }

  .card-head {
    margin-bottom: 14px;
  }

  .samples {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }

  .field {
    display: grid;
    gap: 6px;
    margin-bottom: 12px;
  }

  .field > span {
    color: var(--adi-muted);
    font-size: 12px;
    font-weight: 700;
    letter-spacing: 0.02em;
    text-transform: uppercase;
  }

  .field-row {
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 12px;
  }

  .edit-grid {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 10px 14px;
  }

  .edit-grid .field,
  .resource-row .field {
    margin-bottom: 0;
  }

  .field-wide {
    grid-column: 1 / -1;
  }

  .financial-grid {
    grid-template-columns: repeat(auto-fit, minmax(130px, 1fr));
  }

  .extracted-block textarea {
    min-height: auto;
  }

  .subhead-row {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    margin-top: 4px;
    padding-top: 8px;
    border-top: 1px dashed var(--adi-line);
  }

  .subhead-row h4 {
    margin: 0;
    font-size: 13px;
    font-weight: 700;
  }

  .resource-editor {
    display: grid;
    gap: 10px;
  }

  .resource-editor > button {
    justify-self: start;
  }

  .resource-row {
    display: grid;
    grid-template-columns: minmax(170px, 2.2fr) repeat(4, minmax(72px, 0.8fr)) auto auto;
    align-items: end;
    gap: 10px;
    padding: 12px;
    border: 1px solid var(--adi-line);
    border-radius: 12px;
    background: #fcfcfd;
  }

  .resource-confidence {
    align-self: center;
    color: var(--adi-muted);
    font-size: 11px;
    font-weight: 600;
    white-space: nowrap;
  }

  .ghost.danger {
    border-color: #fecdca;
    color: var(--adi-danger);
  }

  .ghost.danger:hover:not(:disabled) {
    background: var(--adi-danger-soft);
  }

  .edit-grid input:disabled,
  .edit-grid select:disabled,
  .edit-grid textarea:disabled,
  .resource-row input:disabled {
    background: #f9fafb;
    color: var(--adi-muted);
  }

  textarea,
  input,
  select {
    width: 100%;
    border: 1px solid var(--adi-line);
    border-radius: 10px;
    background: #fff;
    padding: 10px 12px;
    color: inherit;
    font: inherit;
  }

  textarea {
    min-height: 250px;
    resize: vertical;
    line-height: 1.5;
  }

  textarea::placeholder,
  input::placeholder {
    color: #98a2b3;
    opacity: 1;
  }

  textarea:focus,
  input:focus,
  select:focus {
    outline: 2px solid var(--adi-accent);
    outline-offset: 1px;
    border-color: transparent;
  }

  button {
    border: 1px solid transparent;
    border-radius: 10px;
    padding: 10px 14px;
    cursor: pointer;
    font: inherit;
    font-weight: 700;
  }

  button:disabled {
    cursor: not-allowed;
    opacity: 0.55;
  }

  .primary {
    background: var(--adi-accent);
    color: #fff;
  }

  .primary:hover:not(:disabled) {
    filter: brightness(1.06);
  }

  .ghost {
    border-color: var(--adi-line);
    background: #fff;
    color: var(--adi-ink);
  }

  .ghost:hover:not(:disabled) {
    background: var(--adi-bg);
  }

  .actions {
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 10px;
    margin-top: 4px;
  }

  .hint {
    color: var(--adi-muted);
    font-size: 13px;
  }

  .hint.ok {
    color: var(--adi-ok);
  }

  .hint.warn {
    color: var(--adi-warn);
  }

  .results {
    display: grid;
    gap: 16px;
  }

  .empty {
    display: grid;
    justify-items: center;
    gap: 8px;
    padding: 60px 20px;
    text-align: center;
  }

  .empty.error {
    padding: 36px 20px;
  }

  .empty-icon {
    display: grid;
    place-items: center;
    width: 46px;
    height: 46px;
    border-radius: 14px;
    background: var(--adi-accent-soft);
    color: var(--adi-accent);
    font-size: 22px;
  }

  .empty p {
    max-width: 420px;
    color: var(--adi-muted);
    font-size: 14px;
  }

  .result-head {
    padding-bottom: 14px;
    border-bottom: 1px solid var(--adi-line);
  }

  .result-head h2 {
    margin-bottom: 4px;
  }

  .badges {
    display: flex;
    flex-wrap: wrap;
    justify-content: flex-end;
    gap: 6px;
  }

  .badge {
    display: inline-flex;
    align-items: center;
    padding: 4px 10px;
    border-radius: 999px;
    font-size: 12px;
    font-weight: 700;
    white-space: nowrap;
  }

  .badge.ok {
    background: var(--adi-ok-soft);
    color: var(--adi-ok);
  }

  .badge.warn {
    background: var(--adi-warn-soft);
    color: var(--adi-warn);
  }

  .badge.status {
    background: #f2f4f7;
    color: #344054;
  }

  .tier-p1 {
    background: var(--adi-danger-soft);
    color: var(--adi-danger);
  }

  .tier-p2 {
    background: var(--adi-ok-soft);
    color: var(--adi-ok);
  }

  .tier-p3 {
    background: #eff8ff;
    color: #175cd3;
  }

  .tier-p4 {
    background: var(--adi-warn-soft);
    color: var(--adi-warn);
  }

  .tier-defer {
    background: #f4f3ff;
    color: #5925dc;
  }

  .tier-drop {
    background: #f2f4f7;
    color: #344054;
  }

  .score-grid {
    display: grid;
    grid-template-columns: 150px minmax(0, 1fr);
    gap: 18px;
    align-items: center;
    padding: 16px;
    border: 1px solid var(--adi-line);
    border-radius: 14px;
    background: #fcfcfd;
  }

  .score-main {
    display: grid;
    gap: 2px;
  }

  .score-label {
    color: var(--adi-muted);
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.08em;
    text-transform: uppercase;
  }

  .score-value {
    font-size: 42px;
    font-weight: 800;
    letter-spacing: -0.04em;
    line-height: 1;
  }

  .score-formula {
    color: var(--adi-muted);
    font-size: 11px;
  }

  .ratings {
    display: grid;
    gap: 10px;
  }

  .rating {
    display: grid;
    gap: 4px;
  }

  .rating-top {
    display: flex;
    align-items: baseline;
    justify-content: space-between;
    gap: 8px;
    font-size: 13px;
    font-weight: 700;
  }

  .rating p {
    color: var(--adi-muted);
    font-size: 12px;
  }

  .bar {
    height: 8px;
    overflow: hidden;
    border-radius: 999px;
    background: #eef2f6;
  }

  .bar > span {
    display: block;
    height: 100%;
    border-radius: 999px;
    background: linear-gradient(90deg, #4f46e5, #7c3aed);
  }

  .tier-note {
    display: grid;
    gap: 6px;
    padding: 14px;
    border: 1px solid var(--adi-line);
    border-radius: 14px;
    background: #fcfcfd;
  }

  .tier-note-head {
    align-items: center;
    justify-content: flex-start;
    flex-wrap: wrap;
  }

  .tier-note p {
    font-size: 13px;
  }

  .tier-note .tier-action {
    font-size: 13px;
  }

  .tier-note .tier-meta {
    color: var(--adi-muted);
    font-size: 11px;
    letter-spacing: 0.02em;
  }

  .tier-guide {
    margin-top: 2px;
    padding-top: 10px;
    border-top: 1px solid var(--adi-line);
  }

  .tier-guide summary {
    color: var(--adi-muted);
    font-size: 12px;
    font-weight: 700;
  }

  .tier-guide-list {
    display: grid;
    gap: 6px;
    margin-top: 10px;
  }

  .tier-guide-item {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr);
    gap: 10px;
    align-items: start;
    padding: 8px 10px;
    border: 1px solid var(--adi-line);
    border-radius: 10px;
    background: #fff;
  }

  .tier-guide-item.current {
    border-color: #c7d2fe;
    background: var(--adi-accent-soft);
  }

  .tier-guide-item strong {
    font-size: 12px;
  }

  .tier-guide-item p {
    color: var(--adi-muted);
    font-size: 11px;
  }

  .tier-tag {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    min-width: 44px;
    padding: 3px 7px;
    border-radius: 999px;
    font-size: 10px;
    font-weight: 800;
    letter-spacing: 0.02em;
  }

  .chip {
    display: inline-flex;
    align-items: center;
    padding: 3px 8px;
    border-radius: 999px;
    background: #f2f4f7;
    color: #475467;
    font-size: 11px;
    font-weight: 700;
    white-space: nowrap;
  }

  .chip-warn {
    background: var(--adi-warn-soft);
    color: var(--adi-warn);
  }

  .chip-ok {
    background: var(--adi-ok-soft);
    color: var(--adi-ok);
  }

  .chip-danger {
    background: var(--adi-danger-soft);
    color: var(--adi-danger);
  }

  .block {
    display: grid;
    gap: 10px;
    padding-top: 14px;
    border-top: 1px solid var(--adi-line);
  }

  .chips {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }

  .clarifications {
    display: grid;
    gap: 8px;
  }

  .clarification {
    display: grid;
    gap: 4px;
    padding: 10px 12px;
    border: 1px solid var(--adi-line);
    border-radius: 12px;
    background: #fcfcfd;
  }

  .clarification-head {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
  }

  .clarification-head strong {
    font-size: 13px;
  }

  .clarification p {
    font-size: 13px;
  }

  .clarification-contact {
    padding: 9px 12px;
    border-radius: 10px;
    background: #f2f4f7;
    color: #475467;
    font-size: 12px;
  }

  code {
    color: var(--adi-accent);
    font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    font-size: 12px;
  }

  .metrics {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 10px;
  }

  .metric {
    display: grid;
    gap: 3px;
    padding: 10px;
    border: 1px solid var(--adi-line);
    border-radius: 10px;
    background: #fcfcfd;
  }

  .metric span {
    color: var(--adi-muted);
    font-size: 11px;
    font-weight: 700;
    letter-spacing: 0.03em;
    text-transform: uppercase;
  }

  .metric strong {
    font-size: 15px;
  }

  table {
    width: 100%;
    border-collapse: collapse;
    font-size: 13px;
  }

  th,
  td {
    padding: 8px 6px;
    border-bottom: 1px solid var(--adi-line);
    text-align: left;
    vertical-align: top;
  }

  th {
    color: var(--adi-muted);
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 0.06em;
    text-transform: uppercase;
  }

  .tag {
    display: inline-flex;
    align-items: center;
    padding: 5px 10px;
    border: 1px solid var(--adi-line);
    border-radius: 999px;
    background: #fcfcfd;
    font-size: 12px;
    font-weight: 600;
  }

  .approve-bar {
    display: flex;
    flex-wrap: wrap;
    align-items: flex-end;
    gap: 10px;
    padding: 14px;
    border: 1px solid var(--adi-line);
    border-radius: 14px;
    background: var(--adi-accent-soft);
  }

  .approve-bar label {
    display: grid;
    gap: 4px;
    min-width: 160px;
    color: var(--adi-muted);
    font-size: 11px;
    font-weight: 700;
    text-transform: uppercase;
  }

  .approve-bar input,
  .approve-bar select {
    min-width: 180px;
    background: #fff;
    font-size: 13px;
  }

  details {
    padding-top: 14px;
    border-top: 1px solid var(--adi-line);
  }

  summary {
    cursor: pointer;
    font-weight: 700;
  }

  details > table,
  details > .audit,
  details > pre,
  details > .json-actions {
    margin-top: 10px;
  }

  .json-actions {
    display: flex;
    justify-content: flex-end;
    gap: 8px;
    margin-top: 8px;
  }

  .json-actions button {
    padding: 6px 10px;
    font-size: 12px;
  }

  pre {
    max-height: 420px;
    overflow: auto;
    margin: 0;
    padding: 14px;
    border-radius: 12px;
    background: #0f172a;
    color: #e2e8f0;
    font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    font-size: 12px;
    line-height: 1.45;
  }

  .audit {
    display: grid;
    gap: 6px;
    margin: 0;
    padding: 0;
    list-style: none;
    font-size: 12px;
  }

  .audit li {
    padding: 8px 10px;
    border: 1px solid var(--adi-line);
    border-radius: 10px;
    background: #fcfcfd;
  }

  .audit-time {
    color: var(--adi-muted);
    font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
    font-size: 11px;
  }

  .warnings {
    display: grid;
    gap: 6px;
    padding: 12px;
    border: 1px solid #fedf89;
    border-radius: 12px;
    background: var(--adi-warn-soft);
    color: var(--adi-warn);
    font-size: 12px;
  }

  .muted {
    color: var(--adi-muted);
    font-size: 12px;
  }

  @media (max-width: 980px) {
    :host {
      padding: 16px;
    }

    .grid {
      grid-template-columns: 1fr;
    }

    .hero {
      flex-direction: column;
    }

    .resource-row {
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }

    .resource-row .field-role {
      grid-column: 1 / -1;
    }
  }

  @media (max-width: 640px) {
    .field-row,
    .metrics,
    .score-grid {
      grid-template-columns: 1fr;
    }

    .edit-grid,
    .financial-grid {
      grid-template-columns: 1fr;
    }

    .field-wide,
    .resource-row .field-role {
      grid-column: auto;
    }

    .resource-row {
      grid-template-columns: 1fr;
    }

    .score-value {
      font-size: 34px;
    }

    .result-head {
      flex-direction: column;
    }

    .badges {
      justify-content: flex-start;
    }
  }
`;
