import { LitElement, css, html } from "lit";
import { customElement, property, state } from "lit/decorators.js";
import type { HomeAssistant, PrecipCardConfig } from "./types.js";

@customElement("precip-card-editor")
export class PrecipCardEditor extends LitElement {
  @property({ attribute: false }) public hass?: HomeAssistant;
  @state() private _config: PrecipCardConfig = { type: "custom:precip-card" };

  static styles = css`
    .editor-grid {
      display: grid;
      gap: 12px;
      padding: 8px 0;
    }
    label {
      display: flex;
      align-items: center;
      justify-content: space-between;
      font-size: 14px;
      color: var(--primary-text-color);
      gap: 12px;
    }
    input[type="text"],
    select {
      flex: 1;
      max-width: 240px;
      padding: 6px 10px;
      border-radius: 6px;
      border: 1px solid var(--divider-color, #cbd5e1);
      background: var(--card-background-color, #fff);
      color: var(--primary-text-color);
    }
    input[type="checkbox"] {
      width: 18px;
      height: 18px;
    }
  `;

  public setConfig(config: PrecipCardConfig): void {
    this._config = { ...config };
  }

  private _updateField<K extends keyof PrecipCardConfig>(
    key: K,
    value: PrecipCardConfig[K]
  ): void {
    this._config = { ...this._config, [key]: value };
    this.dispatchEvent(
      new CustomEvent("config-changed", {
        detail: { config: this._config },
        bubbles: true,
        composed: true,
      })
    );
  }

  protected render() {
    return html`
      <div class="editor-grid">
        <label>
          <span>Status entity</span>
          <input
            type="text"
            .value=${this._config.entity || "sensor.precip_status"}
            @change=${(ev: Event) =>
              this._updateField(
                "entity",
                (ev.target as HTMLInputElement).value.trim() || "sensor.precip_status"
              )}
          />
        </label>
        <label>
          <span>Distance &amp; speed units</span>
          <select
            .value=${this._config.units || "auto"}
            @change=${(ev: Event) =>
              this._updateField(
                "units",
                (ev.target as HTMLSelectElement).value as PrecipCardConfig["units"]
              )}
          >
            <option value="auto" ?selected=${(this._config.units || "auto") === "auto"}>
              Auto (follow integration / HA)
            </option>
            <option value="imperial" ?selected=${this._config.units === "imperial"}>
              Miles (mi / mph)
            </option>
            <option value="metric" ?selected=${this._config.units === "metric"}>
              Kilometers (km / km/h)
            </option>
          </select>
        </label>
        <label>
          <span>Compact mode (header + timeline + facts only)</span>
          <input
            type="checkbox"
            .checked=${Boolean(this._config.compact)}
            @change=${(ev: Event) =>
              this._updateField("compact", (ev.target as HTMLInputElement).checked)}
          />
        </label>
        <label>
          <span>Show radar loop</span>
          <input
            type="checkbox"
            .checked=${this._config.show_radar !== false}
            @change=${(ev: Event) =>
              this._updateField("show_radar", (ev.target as HTMLInputElement).checked)}
          />
        </label>
        <label>
          <span>Show lightning tracking &amp; probability</span>
          <input
            type="checkbox"
            .checked=${this._config.show_lightning !== false}
            @change=${(ev: Event) =>
              this._updateField("show_lightning", (ev.target as HTMLInputElement).checked)}
          />
        </label>
        <label>
          <span>Show radar sources strip</span>
          <input
            type="checkbox"
            .checked=${this._config.show_sources !== false}
            @change=${(ev: Event) =>
              this._updateField("show_sources", (ev.target as HTMLInputElement).checked)}
          />
        </label>
      </div>
    `;
  }
}

declare global {
  interface HTMLElementTagNameMap {
    "precip-card-editor": PrecipCardEditor;
  }
}
