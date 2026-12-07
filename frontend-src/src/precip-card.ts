import { LitElement, css, html, nothing, svg } from "lit";
import { customElement, property, state } from "lit/decorators.js";
import "./components/radar-loop.js";
import "./components/sources-strip.js";
import "./components/timeline-bar.js";
import "./precip-card-editor.js";
import {
  formatDistance,
  formatMotion,
  formatShortTime,
  safeWeatherGovUrl,
  type HassEntity,
  type HomeAssistant,
  type LightningMeta,
  type NWSAlertItem,
  type PrecipCardConfig,
  type PrecipStatusAttributes,
  type UnitSystem,
} from "./types.js";

const HAZARD_META: Record<string, { icon: string; label: string }> = {
  hail: { icon: "🧊", label: "Hail" },
  wind: { icon: "💨", label: "Wind" },
  heavy_rain: { icon: "🌧️", label: "Heavy rain" },
  flooding: { icon: "🌊", label: "Flooding" },
  lightning: { icon: "⚡", label: "Lightning" },
  snow: { icon: "❄️", label: "Snow" },
  ice: { icon: "🧊", label: "Ice" },
  tornado: { icon: "🌪️", label: "Tornado" },
};

function renderPrecipLogo() {
  return svg`
    <svg width="36" height="36" viewBox="0 0 64 64" fill="none" aria-hidden="true">
      <path d="M18 42h24a11 11 0 0 0 1.2-21.9A15 15 0 0 0 14.5 23 10 10 0 0 0 18 42Z" fill="#38bdf8"/>
      <line x1="18" y1="47" x2="15" y2="55" stroke="#0ea5e9" stroke-width="3.5" stroke-linecap="round"/>
      <line x1="27" y1="47" x2="24" y2="55" stroke="#0ea5e9" stroke-width="3.5" stroke-linecap="round"/>
      <line x1="36" y1="47" x2="33" y2="55" stroke="#0ea5e9" stroke-width="3.5" stroke-linecap="round"/>
      <circle cx="48" cy="46" r="11" fill="#0f172a" stroke="#f8fafc" stroke-width="2.5"/>
      <polyline points="48,40 48,46 52,49" stroke="#fbbf24" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"/>
    </svg>
  `;
}

@customElement("precip-card")
export class PrecipCard extends LitElement {
  @property({ attribute: false }) public hass?: HomeAssistant;
  @property({ type: Boolean }) public panelMode = false;

  @state() private _config: PrecipCardConfig = {
    type: "custom:precip-card",
    compact: false,
    show_radar: true,
    show_sources: true,
    show_lightning: true,
    units: "auto",
  };
  @state() private _expandedAlertIdx: number | null = null;
  @state() private _aiExpanded = true;
  @state() private _busy = false;
  @state() private _unitOverride: UnitSystem | null = null;

  public static getConfigElement(): HTMLElement {
    return document.createElement("precip-card-editor");
  }

  public static getStubConfig(): PrecipCardConfig {
    return {
      type: "custom:precip-card",
      entity: "sensor.precip_status",
      compact: false,
      show_radar: true,
      show_sources: true,
      show_lightning: true,
      units: "auto",
    };
  }

  public setConfig(config: PrecipCardConfig): void {
    if (!config) {
      throw new Error("Invalid Precip card configuration");
    }
    this._config = {
      type: config.type || "custom:precip-card",
      entity: config.entity,
      compact: Boolean(config.compact),
      show_radar: config.show_radar !== false,
      show_sources: config.show_sources !== false,
      show_lightning: config.show_lightning !== false,
      units: config.units || "auto",
    };
    this._loadUnitOverride();
  }

  private _unitStorageKey(): string {
    return `precip_card_units:${this._config.entity || "default"}`;
  }

  private _loadUnitOverride(): void {
    try {
      const saved = window.localStorage?.getItem(this._unitStorageKey());
      if (saved === "imperial" || saved === "metric") {
        this._unitOverride = saved;
      } else {
        this._unitOverride = null;
      }
    } catch {
      this._unitOverride = null;
    }
  }

  private _setUnitOverride(unit: UnitSystem): void {
    this._unitOverride = unit;
    try {
      window.localStorage?.setItem(this._unitStorageKey(), unit);
    } catch {
      // ignore storage errors in restricted environments
    }
  }

  private _resolveUnitSystem(attrs: PrecipStatusAttributes): UnitSystem {
    if (this._unitOverride) return this._unitOverride;
    if (this._config.units === "imperial" || this._config.units === "metric") {
      return this._config.units;
    }
    if (attrs.unit_system === "imperial" || attrs.unit_system === "metric") {
      return attrs.unit_system;
    }
    if (this.hass?.config?.unit_system?.length === "mi") {
      return "imperial";
    }
    return "metric";
  }

  public getCardSize(): number {
    return this._config.compact ? 4 : 8;
  }

  static styles = css`
    :host {
      display: block;
    }
    .card {
      background: var(--ha-card-background, var(--card-background-color, #ffffff));
      color: var(--primary-text-color, #0f172a);
      border-radius: var(--ha-card-border-radius, 14px);
      border: 1px solid var(--ha-card-border-color, var(--divider-color, rgba(148, 163, 184, 0.22)));
      box-shadow: var(--ha-card-box-shadow, none);
      padding: 16px;
      display: flex;
      flex-direction: column;
      gap: 14px;
      box-sizing: border-box;
    }
    .header {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 12px;
      flex-wrap: wrap;
    }
    .brand-status {
      display: flex;
      align-items: center;
      gap: 12px;
      min-width: 0;
    }
    .status-title {
      font-size: 20px;
      font-weight: 700;
      line-height: 1.2;
      margin: 0;
    }
    .status-sub {
      font-size: 12px;
      color: var(--secondary-text-color, #64748b);
      margin-top: 2px;
    }
    .sev-pill {
      padding: 5px 12px;
      border-radius: 999px;
      font-size: 12px;
      font-weight: 700;
      color: #ffffff;
      white-space: nowrap;
    }
    .sev-0,
    .sev-1 {
      background: #16a34a;
    }
    .sev-2 {
      background: #2563eb;
    }
    .sev-3 {
      background: #d97706;
    }
    .sev-4 {
      background: #ea580c;
    }
    .sev-5 {
      background: #dc2626;
    }
    .nws-banner {
      border-radius: 10px;
      padding: 10px 12px;
      color: #ffffff;
      cursor: pointer;
    }
    .nws-banner.warning {
      background: linear-gradient(135deg, #dc2626, #991b1b);
    }
    .nws-banner.watch {
      background: linear-gradient(135deg, #ea580c, #c2410c);
    }
    .nws-top {
      display: flex;
      justify-content: space-between;
      align-items: center;
      gap: 8px;
      font-weight: 700;
      font-size: 13px;
    }
    .nws-desc {
      margin-top: 8px;
      font-size: 12px;
      line-height: 1.4;
      white-space: pre-line;
      border-top: 1px solid rgba(255, 255, 255, 0.25);
      padding-top: 8px;
    }
    .nws-link {
      display: inline-block;
      margin-top: 6px;
      color: #fef08a;
      font-weight: 600;
      text-decoration: underline;
    }
    .facts-grid {
      display: grid;
      grid-template-columns: repeat(2, minmax(0, 1fr));
      gap: 10px;
    }
    @media (min-width: 600px) {
      .facts-grid {
        grid-template-columns: repeat(4, minmax(0, 1fr));
      }
    }
    .fact-tile {
      background: var(--secondary-background-color, rgba(148, 163, 184, 0.08));
      border: 1px solid var(--divider-color, rgba(148, 163, 184, 0.2));
      border-radius: 10px;
      padding: 10px;
      display: flex;
      flex-direction: column;
      gap: 4px;
    }
    .fact-label {
      font-size: 11px;
      text-transform: uppercase;
      letter-spacing: 0.04em;
      color: var(--secondary-text-color, #64748b);
      font-weight: 600;
    }
    .fact-val {
      font-size: 15px;
      font-weight: 700;
      display: flex;
      align-items: center;
      gap: 6px;
    }
    .fact-meta {
      font-size: 11px;
      color: var(--secondary-text-color, #64748b);
    }
    .hazards-row {
      display: flex;
      flex-wrap: wrap;
      gap: 6px;
    }
    .hazard-chip {
      font-size: 11px;
      font-weight: 600;
      padding: 3px 8px;
      border-radius: 999px;
      background: rgba(245, 158, 11, 0.16);
      color: var(--primary-text-color);
      border: 1px solid rgba(245, 158, 11, 0.35);
    }
    .ai-box {
      background: var(--secondary-background-color, rgba(148, 163, 184, 0.08));
      border: 1px solid var(--divider-color, rgba(148, 163, 184, 0.2));
      border-radius: 10px;
      padding: 10px 12px;
    }
    .ai-header {
      display: flex;
      justify-content: space-between;
      align-items: center;
      cursor: pointer;
      user-select: none;
      font-size: 12px;
      font-weight: 600;
      color: var(--secondary-text-color, #64748b);
    }
    .ai-headline {
      margin-top: 6px;
      font-size: 14px;
      font-weight: 600;
      line-height: 1.35;
    }
    .ai-details {
      margin-top: 4px;
      font-size: 13px;
      color: var(--secondary-text-color, #64748b);
      line-height: 1.4;
    }
    .footer {
      display: flex;
      justify-content: space-between;
      align-items: center;
      flex-wrap: wrap;
      gap: 8px;
      padding-top: 6px;
      border-top: 1px solid var(--divider-color, rgba(148, 163, 184, 0.2));
      font-size: 12px;
      color: var(--secondary-text-color, #64748b);
    }
    .btn-row {
      display: flex;
      gap: 8px;
    }
    button.action-btn {
      background: var(--secondary-background-color, rgba(148, 163, 184, 0.12));
      color: var(--primary-text-color, #0f172a);
      border: 1px solid var(--divider-color, rgba(148, 163, 184, 0.3));
      border-radius: 8px;
      padding: 6px 12px;
      font-size: 12px;
      font-weight: 600;
      cursor: pointer;
    }
    button.action-btn:hover {
      border-color: var(--primary-color, #0ea5e9);
    }
    button.action-btn:disabled {
      opacity: 0.5;
      cursor: default;
    }
    .header-right {
      display: flex;
      align-items: center;
      gap: 8px;
      flex-wrap: wrap;
    }
    .unit-toggle {
      display: inline-flex;
      align-items: center;
      border-radius: 999px;
      border: 1px solid var(--divider-color, rgba(148, 163, 184, 0.35));
      background: var(--secondary-background-color, rgba(148, 163, 184, 0.1));
      padding: 2px;
      gap: 2px;
    }
    .unit-btn {
      border: none;
      background: transparent;
      color: var(--secondary-text-color, #64748b);
      font-size: 11px;
      font-weight: 700;
      padding: 3px 8px;
      border-radius: 999px;
      cursor: pointer;
      line-height: 1.2;
    }
    .unit-btn.active {
      background: var(--primary-color, #0ea5e9);
      color: #ffffff;
    }
    .lightning-box {
      background: var(--secondary-background-color, rgba(148, 163, 184, 0.08));
      border: 1px solid var(--divider-color, rgba(148, 163, 184, 0.22));
      border-radius: 10px;
      padding: 10px 12px;
      display: flex;
      flex-direction: column;
      gap: 8px;
    }
    .lightning-box.active {
      border-color: rgba(245, 158, 11, 0.55);
      background: rgba(245, 158, 11, 0.09);
    }
    .lightning-box.alert {
      border-color: rgba(239, 68, 68, 0.65);
      background: rgba(239, 68, 68, 0.1);
    }
    .lightning-top {
      display: flex;
      align-items: center;
      justify-content: space-between;
      gap: 8px;
      flex-wrap: wrap;
    }
    .lightning-title {
      display: flex;
      align-items: center;
      gap: 6px;
      font-size: 13px;
      font-weight: 700;
    }
    .lightning-risk-pill {
      font-size: 11px;
      font-weight: 700;
      padding: 2px 8px;
      border-radius: 999px;
      text-transform: capitalize;
    }
    .risk-none {
      background: rgba(148, 163, 184, 0.18);
      color: var(--secondary-text-color, #64748b);
    }
    .risk-low {
      background: rgba(34, 197, 94, 0.18);
      color: #16a34a;
    }
    .risk-moderate {
      background: rgba(245, 158, 11, 0.2);
      color: #d97706;
    }
    .risk-high {
      background: rgba(234, 88, 12, 0.22);
      color: #ea580c;
    }
    .risk-extreme {
      background: rgba(220, 38, 38, 0.22);
      color: #dc2626;
    }
    .lightning-bar-track {
      height: 6px;
      border-radius: 999px;
      background: rgba(148, 163, 184, 0.22);
      overflow: hidden;
    }
    .lightning-bar-fill {
      height: 100%;
      border-radius: 999px;
      transition: width 0.3s ease;
    }
    .lightning-stats {
      display: flex;
      flex-wrap: wrap;
      gap: 12px;
      font-size: 12px;
      color: var(--primary-text-color);
    }
    .lightning-stat-muted {
      color: var(--secondary-text-color, #64748b);
    }
    .lightning-alert-tag {
      display: inline-block;
      padding: 1px 6px;
      border-radius: 999px;
      font-size: 11px;
      font-weight: 700;
      background: #dc2626;
      color: #ffffff;
      margin-left: 4px;
    }
    .compass-arrow {
      display: inline-block;
      font-size: 15px;
      line-height: 1;
    }
  `;

  private _findStatusEntity(): HassEntity | undefined {
    if (!this.hass) return undefined;
    if (this._config.entity && this.hass.states[this._config.entity]) {
      return this.hass.states[this._config.entity];
    }
    if (this.hass.states["sensor.precip_status"]) {
      return this.hass.states["sensor.precip_status"];
    }
    const foundKey = Object.keys(this.hass.states).find(
      (k) => k.startsWith("sensor.precip_") && k.endsWith("_status")
    );
    return foundKey ? this.hass.states[foundKey] : undefined;
  }

  private _statusBannerText(
    phase: string,
    attrs: PrecipStatusAttributes
  ): string {
    const pType =
      attrs.precip_type === "snow"
        ? "Snow"
        : attrs.precip_type === "freezing_rain"
          ? "Freezing rain"
          : attrs.precip_type === "mix"
            ? "Wintry mix"
            : "Rain";

    if (phase === "raining") {
      const endTxt = attrs.end_time
        ? ` · ends ~${formatShortTime(attrs.end_time)}`
        : "";
      return `${pType === "Rain" ? "Raining" : pType}${endTxt}`;
    }
    if (phase === "approaching") {
      const eta = attrs.eta ?? 15;
      return `${pType} in ~${eta} min`;
    }
    return "All clear";
  }

  private async _handleRefresh(): Promise<void> {
    if (!this.hass || this._busy) return;
    this._busy = true;
    try {
      await this.hass.callService("precip", "analyze_now", { force_ai: false });
    } finally {
      setTimeout(() => {
        this._busy = false;
      }, 1000);
    }
  }

  private async _handleSnoozeToggle(currentlySnoozed: boolean): Promise<void> {
    if (!this.hass || this._busy) return;
    this._busy = true;
    try {
      if (currentlySnoozed) {
        await this.hass.callService("precip", "unsnooze", {});
      } else {
        await this.hass.callService("precip", "snooze", { duration: 3 });
      }
    } finally {
      setTimeout(() => {
        this._busy = false;
      }, 600);
    }
  }

  private _renderNwsBanner(alerts: NWSAlertItem[]) {
    if (!alerts || alerts.length === 0) return nothing;
    return html`
      ${alerts.map((alert, idx) => {
        const isWarn = Boolean(
          alert.is_warning ||
            (alert.event && alert.event.toLowerCase().includes("warning"))
        );
        const expanded = this._expandedAlertIdx === idx || this.panelMode;
        const safeUrl = safeWeatherGovUrl(alert.url);
        const expText = alert.expires
          ? `Expires ${formatShortTime(alert.expires)}`
          : "";
        return html`
          <div
            class="nws-banner ${isWarn ? "warning" : "watch"}"
            @click=${() => {
              this._expandedAlertIdx =
                this._expandedAlertIdx === idx ? null : idx;
            }}
          >
            <div class="nws-top">
              <span>🚨 ${alert.event}</span>
              <span>${expText} ${expanded ? "▴" : "▾"}</span>
            </div>
            ${expanded
              ? html`
                  <div class="nws-desc">
                    <div>${alert.headline}</div>
                    ${alert.description ? html`<div>${alert.description}</div>` : nothing}
                    ${safeUrl
                      ? html`
                          <a
                            class="nws-link"
                            href=${safeUrl}
                            target="_blank"
                            rel="noopener noreferrer"
                            @click=${(e: Event) => e.stopPropagation()}
                          >
                            NWS Official Bulletin ↗
                          </a>
                        `
                      : nothing}
                  </div>
                `
              : nothing}
          </div>
        `;
      })}
    `;
  }

  private _renderLightningSection(
    lt: LightningMeta | undefined,
    unitSystem: UnitSystem,
    compact: boolean
  ) {
    if (this._config.show_lightning === false) return nothing;
    const prob = Math.max(0, Math.min(100, Number(lt?.probability ?? 0)));
    const risk = lt?.risk_level || "none";
    const inWatch = Number(lt?.strikes_in_watch ?? 0);
    const inAlert = Number(lt?.strikes_in_alert ?? 0);
    const closestKm = lt?.closest_km ?? null;
    const closestDir = lt?.closest_direction || "";
    const trend = lt?.trend || "none";

    if (compact && prob === 0 && inWatch === 0) {
      return nothing;
    }

    const barColor =
      prob >= 80
        ? "#dc2626"
        : prob >= 55
          ? "#ea580c"
          : prob >= 25
            ? "#f59e0b"
            : "#22c55e";

    const boxCls =
      inAlert > 0 || prob >= 80
        ? "lightning-box alert"
        : inWatch > 0 || prob >= 25
          ? "lightning-box active"
          : "lightning-box";

    const trendIcon =
      trend === "increasing"
        ? "↑ increasing"
        : trend === "decreasing"
          ? "↓ decreasing"
          : trend === "steady"
            ? "→ steady"
            : "";

    const closestTxt =
      closestKm !== null && closestKm !== undefined
        ? `${formatDistance(closestKm, unitSystem)}${closestDir ? ` ${closestDir}` : ""}`
        : "None nearby";

    return html`
      <div class=${boxCls}>
        <div class="lightning-top">
          <span class="lightning-title">
            <span>⚡ Lightning</span>
            <span class="lightning-risk-pill risk-${risk}">${risk}</span>
          </span>
          <span class="lightning-title">${prob}% probability</span>
        </div>
        <div class="lightning-bar-track" aria-hidden="true">
          <div
            class="lightning-bar-fill"
            style="width: ${prob}%; background: ${barColor};"
          ></div>
        </div>
        <div class="lightning-stats">
          <span>
            <strong>Strikes:</strong>
            ${inWatch > 0
              ? html`${inWatch} in watch${inAlert > 0
                  ? html`<span class="lightning-alert-tag">${inAlert} in alert</span>`
                  : nothing}`
              : html`<span class="lightning-stat-muted">0 detected</span>`}
          </span>
          <span>
            <strong>Closest:</strong>
            <span class=${closestKm === null ? "lightning-stat-muted" : ""}>
              ${closestTxt}
            </span>
          </span>
          ${trendIcon
            ? html`<span class="lightning-stat-muted">Trend: ${trendIcon}</span>`
            : nothing}
        </div>
      </div>
    `;
  }

  protected render() {
    const stateObj = this._findStatusEntity();
    if (!stateObj) {
      return html`
        <div class="card">
          <div class="header">
            <div class="brand-status">
              ${renderPrecipLogo()}
              <div>
                <h2 class="status-title">Precip</h2>
                <div class="status-sub">Entity sensor.precip_status not found</div>
              </div>
            </div>
          </div>
        </div>
      `;
    }

    const phase = stateObj.state || "clear";
    const attrs = (stateObj.attributes || {}) as PrecipStatusAttributes;
    const unitSystem = this._resolveUnitSystem(attrs);
    const sev = Math.max(0, Math.min(5, Number(attrs.severity ?? 0)));
    const sevLabel = attrs.severity_label || "None/Trace";
    const compact = Boolean(this._config.compact) && !this.panelMode;
    const showRadar = (this._config.show_radar !== false || this.panelMode) && !compact;
    const showSources =
      (this._config.show_sources !== false || this.panelMode) && !compact;
    const snoozed = Boolean(attrs.snoozed_until);
    const hazards = attrs.hazards || [];
    const rawBearing = attrs.motion_bearing;
    const bearing =
      rawBearing !== null &&
      rawBearing !== undefined &&
      Number.isFinite(Number(rawBearing))
        ? Number(rawBearing)
        : null;
    const motionDisplay = formatMotion(
      bearing,
      attrs.motion_speed_kmh,
      unitSystem,
      attrs.motion
    );
    const aiMeta = attrs.ai;
    const aiSubtitle =
      aiMeta && !aiMeta.enabled
        ? "AI disabled (deterministic mode)"
        : aiMeta && aiMeta.used && aiMeta.model
          ? `${aiMeta.model} · ${formatShortTime(aiMeta.analyzed_at)}`
          : "Deterministic radar analysis · AI idle";

    return html`
      <div class="card">
        <!-- 1. Header -->
        <div class="header">
          <div class="brand-status">
            ${renderPrecipLogo()}
            <div>
              <h2 class="status-title">${this._statusBannerText(phase, attrs)}</h2>
              <div class="status-sub">
                ${snoozed
                  ? `Snoozed until ${formatShortTime(attrs.snoozed_until)}`
                  : attrs.headline || "Radar monitoring active"}
              </div>
            </div>
          </div>
          <div class="header-right">
            <div class="unit-toggle" role="group" aria-label="Distance units">
              <button
                type="button"
                class="unit-btn ${unitSystem === "imperial" ? "active" : ""}"
                @click=${() => this._setUnitOverride("imperial")}
              >
                mi
              </button>
              <button
                type="button"
                class="unit-btn ${unitSystem === "metric" ? "active" : ""}"
                @click=${() => this._setUnitOverride("metric")}
              >
                km
              </button>
            </div>
            <span class="sev-pill sev-${sev}">${sev}/5 ${sevLabel}</span>
          </div>
        </div>

        <!-- 2. NWS Banner -->
        ${this._renderNwsBanner(attrs.nws_alerts || [])}

        <!-- 3. Radar Loop -->
        ${showRadar
          ? html`
              <precip-radar-loop
                .hass=${this.hass}
                .cameraEntityId=${attrs.camera_entity_id || "camera.precip"}
                .cacheBust=${attrs.last_update || stateObj.last_updated || ""}
              ></precip-radar-loop>
            `
          : nothing}

        <!-- 4. 2-Hour Timeline -->
        <precip-timeline-bar
          .timeline=${attrs.forecast_timeline || []}
          .etaMinutes=${attrs.eta ?? null}
          .endTimeIso=${attrs.end_time ?? null}
        ></precip-timeline-bar>

        <!-- 5. Key Facts -->
        <div class="facts-grid">
          <div class="fact-tile">
            <span class="fact-label">${phase === "raining" ? "Est. End" : "ETA"}</span>
            <span class="fact-val">
              ${phase === "raining"
                ? attrs.end_time
                  ? `~${formatShortTime(attrs.end_time)}`
                  : "Ending soon"
                : attrs.eta !== null && attrs.eta !== undefined
                  ? `~${attrs.eta} min`
                  : "None"}
            </span>
            <span class="fact-meta">
              ${attrs.end_time && attrs.end_uncertainty_min
                ? `±${attrs.end_uncertainty_min} min`
                : "Within alert radius"}
            </span>
          </div>

          <div class="fact-tile">
            <span class="fact-label">Severity</span>
            <span class="fact-val">${sev}/5 ${sevLabel}</span>
            <span class="fact-meta">
              ${attrs.trend ? `Trend: ${attrs.trend}` : "Path peak"}
            </span>
          </div>

          <div class="fact-tile">
            <span class="fact-label">Motion</span>
            <span class="fact-val">
              ${bearing !== null
                ? html`
                    <span
                      class="compass-arrow"
                      style="transform: rotate(${bearing}deg)"
                      aria-hidden="true"
                      >↑</span
                    >
                  `
                : nothing}
              <span>${motionDisplay}</span>
            </span>
            <span class="fact-meta">
              ${bearing !== null ? `Bearing ${Math.round(bearing)}°` : "No translation"}
            </span>
          </div>

          <div class="fact-tile">
            <span class="fact-label">Confidence</span>
            <span class="fact-val">${attrs.confidence ?? 0}%</span>
            <span class="fact-meta">
              ${(attrs.providers || []).filter((p) => p.status === "online").length}
              sources online
            </span>
          </div>
        </div>

        <!-- 5b. Lightning Strikes Tracking & Probability -->
        ${this._renderLightningSection(attrs.lightning, unitSystem, compact)}

        ${hazards.length > 0
          ? html`
              <div class="hazards-row">
                ${hazards.map((h) => {
                  const meta = HAZARD_META[h] || { icon: "⚠️", label: h };
                  return html`
                    <span class="hazard-chip">${meta.icon} ${meta.label}</span>
                  `;
                })}
              </div>
            `
          : nothing}

        <!-- 6. AI Summary -->
        ${!compact
          ? html`
              <div class="ai-box">
                <div
                  class="ai-header"
                  @click=${() => {
                    this._aiExpanded = !this._aiExpanded;
                  }}
                >
                  <span>Forecast Summary · ${aiSubtitle}</span>
                  <span>${this._aiExpanded || this.panelMode ? "▴" : "▾"}</span>
                </div>
                ${this._aiExpanded || this.panelMode
                  ? html`
                      <div class="ai-headline">${attrs.headline || "All clear"}</div>
                      ${attrs.details
                        ? html`<div class="ai-details">${attrs.details}</div>`
                        : nothing}
                    `
                  : nothing}
              </div>
            `
          : nothing}

        <!-- 7. Sources Strip -->
        ${showSources
          ? html`
              <precip-sources-strip
                .providers=${attrs.providers || []}
              ></precip-sources-strip>
            `
          : nothing}

        <!-- 8. Footer -->
        <div class="footer">
          <span>
            Updated ${formatShortTime(attrs.last_update)} · next
            ${formatShortTime(attrs.next_update)}
          </span>
          <div class="btn-row">
            <button
              type="button"
              class="action-btn"
              ?disabled=${this._busy}
              @click=${this._handleRefresh}
            >
              ↻ Refresh
            </button>
            <button
              type="button"
              class="action-btn"
              ?disabled=${this._busy}
              @click=${() => this._handleSnoozeToggle(snoozed)}
            >
              ${snoozed ? "🔔 Unsnooze" : "🔕 Snooze this storm"}
            </button>
          </div>
        </div>
      </div>
    `;
  }
}

@customElement("precip-panel")
export class PrecipPanel extends LitElement {
  @property({ attribute: false }) public hass?: HomeAssistant;
  @property({ type: Boolean }) public narrow = false;

  static styles = css`
    :host {
      display: block;
      min-height: 100vh;
      background: var(--primary-background-color, #f8fafc);
      color: var(--primary-text-color, #0f172a);
      box-sizing: border-box;
    }
    .topbar {
      display: flex;
      align-items: center;
      gap: 12px;
      height: 56px;
      padding: 0 16px;
      background: var(--app-header-background-color, var(--card-background-color, #ffffff));
      color: var(--app-header-text-color, var(--primary-text-color, #0f172a));
      border-bottom: 1px solid var(--divider-color, rgba(148, 163, 184, 0.2));
    }
    .topbar h1 {
      font-size: 18px;
      font-weight: 600;
      margin: 0;
    }
    .menu-btn {
      background: transparent;
      border: none;
      color: inherit;
      font-size: 20px;
      cursor: pointer;
      padding: 6px;
      border-radius: 6px;
    }
    .panel-body {
      max-width: 920px;
      margin: 0 auto;
      padding: 16px;
    }
  `;

  private _toggleSidebar(): void {
    this.dispatchEvent(
      new CustomEvent("hass-toggle-menu", { bubbles: true, composed: true })
    );
  }

  protected render() {
    return html`
      <div class="topbar">
        ${this.narrow
          ? html`
              <button
                type="button"
                class="menu-btn"
                aria-label="Open sidebar"
                @click=${this._toggleSidebar}
              >
                ☰
              </button>
            `
          : nothing}
        <h1>Precip — Radar Nowcast</h1>
      </div>
      <div class="panel-body">
        <precip-card .hass=${this.hass} .panelMode=${true}></precip-card>
      </div>
    `;
  }
}

declare global {
  interface HTMLElementTagNameMap {
    "precip-card": PrecipCard;
    "precip-panel": PrecipPanel;
  }
  interface Window {
    customCards?: Array<Record<string, unknown>>;
  }
}

window.customCards = window.customCards || [];
if (!window.customCards.some((c) => c.type === "precip-card")) {
  window.customCards.push({
    type: "precip-card",
    name: "Precip Radar Nowcast",
    description:
      "Multi-radar precipitation nowcast, ETA timeline, severity pill, and AI storm summary.",
    preview: true,
    documentationURL: "https://github.com/jray222/precip",
  });
}
