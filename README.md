<p align="center">
  <img src="icon.png" alt="Precip logo" width="128" height="128" />
</p>

# Precip (`precip`) — AI Radar Nowcast for Home Assistant

**Precip** is a HACS custom integration for Home Assistant that cross-checks multiple live weather radar feeds every 15 minutes, computes storm motion/ETA/duration deterministically using 2D FFT phase correlation and semi-Lagrangian advection, and calls an **AI vision model of your choice** *only* when precipitation enters your watch radius or radar sources disagree.

Built with first-class support for both **severe convective storms** (hail, bow echoes, damaging wind, flash flooding) and **winter precipitation** (snow bands, sleet, freezing rain / icing), with US providers (IEM NEXRAD, NOAA MRMS, NWS Alerts) enabled automatically for US homes while remaining fully global-capable.

---

## Highlights

- **Deterministic First, AI Second (~$0 on clear days):** Local numpy/Pillow pixel analysis runs every 15 minutes. If skies are clear within your watch radius and providers agree, **zero AI calls** are made. Works 100% offline from AI (`AI backend = None`) or gracefully falls back if an AI provider times out.
- **Multi-Provider Consensus:** Pulls frames in parallel from RainViewer, Iowa State Mesonet NEXRAD (`n0q`), NOAA MRMS, OpenWeatherMap (optional), Open-Meteo 15-minute numeric precipitation, and NWS Active Alerts. Requires **≥ 2 independent sources** to agree before alerting on approaching rain (with immediate bypass for official NWS Warnings).
- **0–5 Severity & Hazard Scoring:** Rates every event from `0 (None/Trace)` to `5 (Dangerous)` with explicit hazard tags (`hail`, `wind`, `heavy_rain`, `flooding`, `lightning`, `snow`, `ice`, `tornado`). Freezing rain is never scored below `3 (Strong)`.
- **Zero-Setup Sidebar Panel & Lovelace Card:** Ships with a built-in **Precip** sidebar panel (`/precip`) and auto-registered `custom:precip-card` (no manual dashboard resource configuration required), plus `camera.precip` serving a 10-frame animated radar + extrapolated `FORECAST` GIF loop.
- **Clean Mobile Notification Lifecycle:**
  1. **Approaching:** Updates in-place (reusing the same notification `tag`) every 15-minute tick until arrival.
  2. **Arrival:** Sends **one** audible `"Rain started · Severity X/5 · Est. end ~HH:MM"` notification.
  3. **During storm:** Stays completely silent unless the estimated end shifts by ≥ 20 minutes or severity changes, in which case it updates the existing notification **silently** (`push.sound: none` / `importance: low`).
  4. **Clear:** Dismisses the banner automatically via `clear_notification` with zero end-of-storm spam (configurable).
  5. **Tap to Open:** Tapping any notification on iOS or Android opens `/precip` directly, with an `"NWS details"` button on official NWS Warnings and a `"Snooze this storm"` action button.

---

## Installation (HACS Custom Repository)

1. Open **HACS** in Home Assistant → **Integrations** → top-right menu (`⋮`) → **Custom repositories**.
2. Add `https://github.com/jray222/precip` with category **Integration**.
3. Click **Download** on **Precip**, then **restart Home Assistant**.
4. Go to **Settings → Devices & Services → Add Integration** and search for **Precip**.

---

## Dashboard Card & Sidebar Panel

Precip automatically registers:
- **`/precip` Sidebar Panel:** Full-width radar loop, 2-hour 15-minute intensity timeline, NWS warning banner, severity & hazard chips, AI summary, and provider agreement strip.
- **`custom:precip-card`:** Available directly in the Lovelace card picker with a visual editor:

```yaml
type: custom:precip-card
entity: sensor.precip_status
compact: false      # true = header + timeline + key facts only (great for mobile views)
show_radar: true
show_sources: true
```

---

## Choosing an AI Provider

Because Precip gates AI calls behind local radar detection, a typical clear day uses **0 tokens**, and an all-day storm uses ~20–40 calls (~1.5k image + ~1k text input tokens, ~200 output tokens per call).

| Tier | Recommended Option | Why | Est. Monthly Cost* |
|---|---|---|---|
| **Best Value (Default)** | **Claude Haiku** (`claude-haiku-4-5` / latest) or **Gemini Flash-Lite** via Home Assistant **`ai_task`** | Reliable map/legend reading, strict structured JSON adherence, no API keys stored inside Precip | **~$0.05 – $0.50 / mo** |
| **Lowest Cost ($0)** | **Google Gemini (AI Studio Free Tier)** | Rate limits easily cover ≤ 100 gated calls/day. *(Note: review Google AI Studio free-tier terms, as free-tier prompts/images may be used for model improvement; paid billing disables training use.)* | **$0 / mo** |
| **100% Local / Private** | **Ollama** (`http://localhost:11434/v1`) with a vision model (`qwen2.5-vl`, `gemma3`) | Zero cloud traffic, zero cost; deterministic radar math handles exact ETA/motion | **$0 / mo** *(GPU/fast CPU)* |
| **Premium** | Gemini Flash / GPT-4o-mini / Claude Sonnet | Stronger on subtle convective structures (bow echoes, mesoscale banding), 5–15× higher token cost | **$1 – $8 / mo** |

*\*Pricing changes frequently — verify current token rates on [Google AI](https://ai.google.dev/pricing), [Anthropic](https://www.anthropic.com/pricing), and [OpenAI](https://openai.com/api/pricing).*

### Benchmarking on Your Own Storms (`precip.benchmark_ai`)
Precip saves anonymized storm composite snapshots in `/config/precip/events/` (automatically pruned after 7 days). Call the **`precip.benchmark_ai`** service from **Developer Tools → Actions** at any time to run your real local storms through every configured `ai_task` / AI backend and compare agreement rate, latency, token usage, and cost in `/config/precip/benchmark_report.json`.

---

## Entities & Services

### Entities
| Entity ID | Type | Description |
|---|---|---|
| `sensor.precip_status` | `enum` | `clear`, `approaching`, or `raining` (carries full card attributes) |
| `sensor.precip_severity` | `int` (`0–5`) | Deterministic + AI-verified severity score, label, reasons & hazards |
| `sensor.precip_eta` | `duration` (`min`) | Minutes until arrival (`arrival_time` attribute) |
| `sensor.precip_end_time` | `timestamp` | Estimated precipitation end timestamp (`uncertainty_minutes` attribute) |
| `sensor.precip_intensity` | `enum` | `none`, `light`, `moderate`, `heavy`, `severe` |
| `sensor.precip_confidence` | `%` | Weighted multi-provider consensus confidence |
| `sensor.precip_motion` | `text` | Storm motion vector, e.g. `NE 42 km/h` |
| `sensor.precip_summary` | `text` | Plain-English storm headline (≤ 255 chars) |
| `sensor.precip_ai_cost_today` | `monetary` (`USD`) | Estimated daily AI spend + call/token counters |
| `binary_sensor.precip_precip_incoming` | `moisture` | `on` whenever `approaching` or `raining` |
| `binary_sensor.precip_provider_<key>` | `connectivity` | Per-provider diagnostic health & attribution |
| `camera.precip` | `camera` | Animated 512×512 radar + extrapolated `FORECAST` GIF loop |

### Services
- `precip.analyze_now` (`force_ai: false`): Trigger an immediate radar refresh (optionally forcing an AI vision call).
- `precip.snooze` (`duration: 3`): Mute notifications for the current storm event only (never mutes NWS Warnings).
- `precip.unsnooze`: Clear active storm snooze.
- `precip.benchmark_ai` (`max_events: 5`): Benchmark configured AI backends against saved storm snapshots.

---

## Sample Automations

### Close Garage / Awning When Strong Storm (Severity ≥ 3) Is Within 20 Minutes
```yaml
automation:
  - alias: "Retract patio awning before strong storm"
    trigger:
      - platform: event
        event_type: precip_event
    condition:
      - condition: template
        value_template: >
          {{ trigger.event.data.phase == 'approaching'
             and (trigger.event.data.severity | int(0)) >= 3
             and (trigger.event.data.eta_minutes | int(999)) <= 20 }}
    action:
      - action: cover.close_cover
        target:
          entity_id: cover.patio_awning
```

### Announce Severe Weather or Hail Risk on Smart Speakers
```yaml
automation:
  - alias: "TTS announcement for severe storm or hail"
    trigger:
      - platform: numeric_state
        entity_id: sensor.precip_severity
        above: 3
    action:
      - action: tts.speak
        target:
          entity_id: tts.home_assistant_cloud
        data:
          media_player_entity_id: media_player.kitchen_speaker
          message: "Heads up: {{ states('sensor.precip_summary') }}"
```

---

## Data Providers, Attribution & Terms of Service

Precip is intended for personal household Home Assistant installations. Please respect each upstream provider's attribution and Terms of Service:

| Provider | Coverage | Attribution & Terms of Service |
|---|---|---|
| **RainViewer** | Global | Radar data provided by [RainViewer](https://www.rainviewer.com) · [Terms](https://www.rainviewer.com/terms.html) |
| **IEM NEXRAD** | US | Courtesy of [Iowa Environmental Mesonet](https://mesonet.agron.iastate.edu/), Iowa State University · [Disclaimer](https://mesonet.agron.iastate.edu/disclaimer.php) |
| **NOAA MRMS** | US | NOAA/NCEP Multi-Radar Multi-Sensor [OpenGeo WMS](https://opengeo.ncep.noaa.gov/geoserver/www/index.html) · [NWS Disclaimer](https://www.weather.gov/disclaimer) |
| **OpenWeatherMap** | Global | Weather map tiles by [OpenWeather](https://openweathermap.org/) · [Terms](https://openweather.co.uk/storage/app/media/Terms/Openweather_terms_and_conditions_of_sale.pdf) |
| **Open-Meteo** | Global | Numeric forecast data by [Open-Meteo.com](https://open-meteo.com/) (CC BY 4.0) · [Terms](https://open-meteo.com/en/terms) |
| **NWS Alerts API** | US | Official alerts from the [National Weather Service API](https://www.weather.gov/documentation/services-web-api) *(Precip displays NWS warnings as-is and is not a substitute for NOAA Weather Radio or emergency Wireless Emergency Alerts)* |

---

## Privacy & Security

- **Outbound Requests:** Radar and weather requests use fixed HTTPS provider templates only. If you configure a custom OpenAI-compatible endpoint (e.g., Ollama), Precip validates `http(s)` schemes and blocks link-local/cloud metadata addresses.
- **What Is Sent to AI:** When AI is enabled and precipitation enters your watch radius, Precip sends the cropped radar composite image (centered on your home) and numeric weather summary (without exact street address) to your chosen AI provider. Choose **Ollama** or **None** to keep 100% of data on your LAN.
- **Diagnostics Redaction:** API keys and exact coordinates are automatically redacted in Home Assistant Diagnostics downloads.

---

## License

MIT License — see [LICENSE](LICENSE).
