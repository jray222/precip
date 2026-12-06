import { LitElement, css, html, nothing } from "lit";
import { customElement, property, state } from "lit/decorators.js";
import type { HomeAssistant } from "../types.js";

@customElement("precip-radar-loop")
export class PrecipRadarLoop extends LitElement {
  @property({ attribute: false }) public hass?: HomeAssistant;
  @property({ type: String }) public cameraEntityId = "camera.precip";
  @property({ type: String }) public cacheBust = "";

  @state() private _paused = false;
  @state() private _frozenDataUrl: string | null = null;
  @state() private _imgError = false;

  static styles = css`
    :host {
      display: block;
    }
    .radar-wrap {
      position: relative;
      width: 100%;
      max-width: 520px;
      margin: 0 auto;
      aspect-ratio: 1 / 1;
      border-radius: 12px;
      overflow: hidden;
      background: #0f172a;
      border: 1px solid var(--divider-color, rgba(148, 163, 184, 0.25));
    }
    img {
      width: 100%;
      height: 100%;
      object-fit: cover;
      display: block;
    }
    .controls {
      position: absolute;
      right: 10px;
      bottom: 10px;
      display: flex;
      gap: 6px;
    }
    button {
      background: rgba(15, 23, 42, 0.84);
      color: #f8fafc;
      border: 1px solid rgba(148, 163, 184, 0.35);
      border-radius: 999px;
      padding: 5px 12px;
      font-size: 12px;
      font-weight: 600;
      cursor: pointer;
      backdrop-filter: blur(4px);
    }
    button:hover {
      background: rgba(30, 41, 59, 0.95);
    }
    .placeholder {
      display: flex;
      align-items: center;
      justify-content: center;
      height: 100%;
      color: #94a3b8;
      font-size: 13px;
      text-align: center;
      padding: 16px;
    }
  `;

  private _cameraUrl(): string | null {
    if (!this.hass || !this.cameraEntityId.startsWith("camera.")) return null;
    const camState = this.hass.states[this.cameraEntityId];
    if (!camState) return null;
    const picture = camState.attributes.entity_picture as string | undefined;
    if (!picture || typeof picture !== "string") return null;
    if (!picture.startsWith("/") || picture.startsWith("//")) return null;
    const sep = picture.includes("?") ? "&" : "?";
    const bust = encodeURIComponent(this.cacheBust || camState.last_updated || "1");
    return `${picture}${sep}cb=${bust}`;
  }

  private _togglePause(): void {
    if (!this._paused) {
      const img = this.renderRoot.querySelector("img") as HTMLImageElement | null;
      if (img && img.complete && img.naturalWidth > 0) {
        const canvas = document.createElement("canvas");
        canvas.width = img.naturalWidth;
        canvas.height = img.naturalHeight;
        const ctx = canvas.getContext("2d");
        if (ctx) {
          try {
            ctx.drawImage(img, 0, 0);
            this._frozenDataUrl = canvas.toDataURL("image/png");
          } catch {
            this._frozenDataUrl = null;
          }
        }
      }
      this._paused = true;
    } else {
      this._paused = false;
      this._frozenDataUrl = null;
    }
  }

  protected render() {
    const liveUrl = this._cameraUrl();
    if (!liveUrl || this._imgError) {
      return html`
        <div class="radar-wrap">
          <div class="placeholder">Radar imagery unavailable</div>
        </div>
      `;
    }

    const src = this._paused && this._frozenDataUrl ? this._frozenDataUrl : liveUrl;
    return html`
      <div class="radar-wrap">
        <img
          src=${src}
          alt="Precip animated radar and forecast loop"
          @error=${() => {
            this._imgError = true;
          }}
          @load=${() => {
            this._imgError = false;
          }}
        />
        <div class="controls">
          <button type="button" @click=${this._togglePause}>
            ${this._paused ? "▶ Play loop" : "⏸ Pause"}
          </button>
        </div>
      </div>
    `;
  }
}

declare global {
  interface HTMLElementTagNameMap {
    "precip-radar-loop": PrecipRadarLoop;
  }
}

export { nothing };
