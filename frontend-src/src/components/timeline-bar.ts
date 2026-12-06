import { LitElement, css, html } from "lit";
import { customElement, property } from "lit/decorators.js";
import { formatShortTime, type TimelineItem } from "../types.js";

@customElement("precip-timeline-bar")
export class PrecipTimelineBar extends LitElement {
  @property({ attribute: false }) public timeline: TimelineItem[] = [];
  @property({ type: Number }) public etaMinutes: number | null = null;
  @property({ type: String }) public endTimeIso: string | null = null;

  static styles = css`
    :host {
      display: block;
    }
    .timeline-container {
      background: var(
        --secondary-background-color,
        rgba(148, 163, 184, 0.08)
      );
      border-radius: 10px;
      padding: 10px 12px;
      border: 1px solid var(--divider-color, rgba(148, 163, 184, 0.2));
    }
    .top-labels {
      display: flex;
      justify-content: space-between;
      align-items: center;
      font-size: 11px;
      color: var(--secondary-text-color, #64748b);
      margin-bottom: 6px;
      font-weight: 500;
    }
    .bar {
      display: grid;
      grid-template-columns: repeat(auto-fit, minmax(18px, 1fr));
      gap: 3px;
      height: 22px;
      align-items: stretch;
    }
    .slot {
      border-radius: 4px;
      position: relative;
      transition: transform 0.15s ease;
    }
    .slot.int-none {
      background: rgba(148, 163, 184, 0.22);
    }
    .slot.int-light {
      background: #4ade80;
    }
    .slot.int-moderate {
      background: #facc15;
    }
    .slot.int-heavy {
      background: #f97316;
    }
    .slot.int-severe {
      background: #ef4444;
    }
    .slot.now-marker {
      outline: 2px solid var(--primary-text-color, #0f172a);
      outline-offset: 1px;
    }
    .ticks {
      display: flex;
      justify-content: space-between;
      margin-top: 6px;
      font-size: 11px;
      color: var(--secondary-text-color, #64748b);
    }
    .legend {
      display: flex;
      flex-wrap: wrap;
      gap: 8px;
      margin-top: 6px;
      font-size: 10px;
      color: var(--secondary-text-color, #64748b);
    }
    .dot {
      display: inline-block;
      width: 8px;
      height: 8px;
      border-radius: 2px;
      margin-right: 3px;
      vertical-align: middle;
    }
  `;

  protected render() {
    const slots: TimelineItem[] =
      this.timeline && this.timeline.length > 0
        ? this.timeline.slice(0, 9)
        : Array.from({ length: 9 }, (_, idx) => ({
            time: "",
            offset_min: idx * 15,
            intensity: "none",
            dbz: 0,
          }));

    const etaBadge =
      this.etaMinutes !== null && this.etaMinutes > 0
        ? `Arrives +${this.etaMinutes}m`
        : this.etaMinutes === 0
          ? "Overhead now"
          : "Next 2 hours";
    const endBadge = this.endTimeIso
      ? `Ends ~${formatShortTime(this.endTimeIso)}`
      : "+120m";

    return html`
      <div class="timeline-container">
        <div class="top-labels">
          <span>Now</span>
          <span>${etaBadge}</span>
          <span>${endBadge}</span>
        </div>
        <div class="bar" role="list" aria-label="2-hour precipitation forecast timeline">
          ${slots.map((slot, idx) => {
            const safeInt = ["none", "light", "moderate", "heavy", "severe"].includes(
              slot.intensity
            )
              ? slot.intensity
              : "none";
            return html`
              <div
                role="listitem"
                class="slot int-${safeInt} ${idx === 0 ? "now-marker" : ""}"
                title="+${slot.offset_min}m: ${safeInt} (${slot.dbz} dBZ)"
              ></div>
            `;
          })}
        </div>
        <div class="ticks">
          <span>0m</span>
          <span>+30m</span>
          <span>+60m</span>
          <span>+90m</span>
          <span>+120m</span>
        </div>
        <div class="legend">
          <span><i class="dot" style="background:#4ade80"></i>Light</span>
          <span><i class="dot" style="background:#facc15"></i>Moderate</span>
          <span><i class="dot" style="background:#f97316"></i>Heavy</span>
          <span><i class="dot" style="background:#ef4444"></i>Severe</span>
        </div>
      </div>
    `;
  }
}

declare global {
  interface HTMLElementTagNameMap {
    "precip-timeline-bar": PrecipTimelineBar;
  }
}
