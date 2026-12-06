import { LitElement, css, html, nothing } from "lit";
import { customElement, property } from "lit/decorators.js";
import { formatShortTime, type ProviderStatusItem } from "../types.js";

@customElement("precip-sources-strip")
export class PrecipSourcesStrip extends LitElement {
  @property({ attribute: false }) public providers: ProviderStatusItem[] = [];

  static styles = css`
    :host {
      display: block;
    }
    .sources-wrap {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
    }
    .chip {
      display: inline-flex;
      align-items: center;
      gap: 5px;
      padding: 4px 9px;
      border-radius: 999px;
      font-size: 11px;
      font-weight: 500;
      border: 1px solid var(--divider-color, rgba(148, 163, 184, 0.25));
      background: var(
        --secondary-background-color,
        rgba(148, 163, 184, 0.08)
      );
      color: var(--primary-text-color, #0f172a);
    }
    .chip.agrees {
      border-color: rgba(34, 197, 94, 0.45);
    }
    .chip.disagrees {
      border-color: rgba(245, 158, 11, 0.55);
    }
    .chip.offline {
      border-color: rgba(239, 68, 68, 0.45);
      opacity: 0.8;
    }
    .badge {
      font-weight: 700;
    }
    .badge.ok {
      color: #16a34a;
    }
    .badge.no {
      color: #d97706;
    }
    .badge.off {
      color: #dc2626;
    }
    .time {
      color: var(--secondary-text-color, #64748b);
      font-size: 10px;
    }
  `;

  protected render() {
    if (!this.providers || this.providers.length === 0) {
      return nothing;
    }

    return html`
      <div class="sources-wrap">
        ${this.providers.map((p) => {
          const isOffline = p.status !== "online";
          const cls = isOffline
            ? "offline"
            : p.agrees === false
              ? "disagrees"
              : "agrees";
          const icon = isOffline ? "⚠" : p.agrees === false ? "✗" : "✓";
          const badgeCls = isOffline ? "off" : p.agrees === false ? "no" : "ok";
          const frameTxt = p.last_frame ? formatShortTime(p.last_frame) : "offline";
          return html`
            <span class="chip ${cls}" title="${p.name}: ${isOffline ? "offline" : p.agrees === false ? "disagrees" : "agrees"}">
              <span class="badge ${badgeCls}">${icon}</span>
              <span>${p.name}</span>
              <span class="time">· ${frameTxt}</span>
            </span>
          `;
        })}
      </div>
    `;
  }
}

declare global {
  interface HTMLElementTagNameMap {
    "precip-sources-strip": PrecipSourcesStrip;
  }
}
