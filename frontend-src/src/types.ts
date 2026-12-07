export interface TimelineItem {
  time: string;
  offset_min: number;
  intensity: "none" | "light" | "moderate" | "heavy" | "severe";
  dbz: number;
}

export interface ProviderStatusItem {
  key: string;
  name: string;
  status: "online" | "offline";
  agrees: boolean | null;
  last_frame?: string | null;
  eta?: number | null;
  peak_dbz?: number;
}

export interface NWSAlertItem {
  event: string;
  severity: string;
  expires?: string | null;
  headline: string;
  description?: string;
  url?: string | null;
  is_warning?: boolean;
}

export interface AIMeta {
  enabled: boolean;
  used: boolean;
  model?: string | null;
  analyzed_at?: string | null;
}

export interface LightningMeta {
  probability: number;
  risk_level: "none" | "low" | "moderate" | "high" | "extreme";
  strikes_in_watch: number;
  strikes_in_alert: number;
  closest_km?: number | null;
  closest_mi?: number | null;
  closest_bearing?: number | null;
  closest_direction?: string | null;
  trend?: "none" | "increasing" | "steady" | "decreasing";
  last_strike?: string | null;
  reasons?: string[];
  source_online?: boolean;
}

export type UnitSystem = "imperial" | "metric";

export interface PrecipStatusAttributes {
  event_id?: string | null;
  headline?: string;
  details?: string;
  severity?: number;
  severity_label?: string;
  severity_reasons?: string[];
  hazards?: string[];
  precip_type?: string;
  trend?: string;
  eta?: number | null;
  duration_min?: number | null;
  end_time?: string | null;
  end_uncertainty_min?: number;
  unit_system?: UnitSystem;
  watch_radius_km?: number;
  alert_radius_km?: number;
  motion?: string;
  motion_bearing?: number | null;
  motion_speed_kmh?: number;
  motion_speed_mph?: number;
  confidence?: number;
  lightning?: LightningMeta;
  camera_entity_id?: string;
  providers?: ProviderStatusItem[];
  nws_alerts?: NWSAlertItem[];
  forecast_timeline?: TimelineItem[];
  ai?: AIMeta;
  last_update?: string;
  next_update?: string;
  snoozed_until?: string | null;
}

export interface HassEntity {
  entity_id: string;
  state: string;
  attributes: Record<string, unknown>;
  last_changed?: string;
  last_updated?: string;
}

export interface HomeAssistant {
  states: Record<string, HassEntity>;
  callService: (
    domain: string,
    service: string,
    serviceData?: Record<string, unknown>
  ) => Promise<unknown>;
  themes?: { darkMode?: boolean };
  config?: {
    unit_system?: {
      length?: string;
    };
  };
}

export interface PrecipCardConfig {
  type: string;
  entity?: string;
  compact?: boolean;
  show_radar?: boolean;
  show_sources?: boolean;
  show_lightning?: boolean;
  units?: "auto" | UnitSystem;
}

export const KM_TO_MI = 0.621371192237334;

export function bearingToCardinal(deg?: number | null): string {
  if (deg === null || deg === undefined || !Number.isFinite(Number(deg))) {
    return "";
  }
  const dirs = ["N", "NE", "E", "SE", "S", "SW", "W", "NW"];
  const idx = Math.floor((((Number(deg) % 360) + 360) % 360 + 22.5) / 45) % 8;
  return dirs[idx];
}

export function formatMotion(
  bearing: number | null | undefined,
  speedKmh: number | undefined,
  unitSystem: UnitSystem,
  fallback?: string
): string {
  if (
    bearing === null ||
    bearing === undefined ||
    speedKmh === undefined ||
    !Number.isFinite(Number(speedKmh))
  ) {
    return fallback || "Stationary";
  }
  const kmh = Number(speedKmh);
  if (kmh < 2) return "Stationary";
  const card = bearingToCardinal(bearing);
  if (unitSystem === "imperial") {
    return `${card} ${Math.round(kmh * KM_TO_MI)} mph`;
  }
  return `${card} ${Math.round(kmh)} km/h`;
}

export function formatDistance(
  km: number | null | undefined,
  unitSystem: UnitSystem,
  decimals = 1
): string {
  if (km === null || km === undefined || !Number.isFinite(Number(km))) {
    return "—";
  }
  const val = unitSystem === "imperial" ? Number(km) * KM_TO_MI : Number(km);
  const unit = unitSystem === "imperial" ? "mi" : "km";
  return decimals <= 0 ? `${Math.round(val)} ${unit}` : `${val.toFixed(decimals)} ${unit}`;
}

export function formatShortTime(iso?: string | null): string {
  if (!iso) return "—";
  const dt = new Date(iso);
  if (Number.isNaN(dt.getTime())) return "—";
  return dt.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" });
}

export function safeWeatherGovUrl(raw?: string | null): string | null {
  if (!raw || typeof raw !== "string") return null;
  try {
    const parsed = new URL(raw);
    const host = parsed.hostname.toLowerCase();
    if (
      parsed.protocol === "https:" &&
      (host === "weather.gov" || host.endsWith(".weather.gov"))
    ) {
      return parsed.toString();
    }
  } catch {
    return null;
  }
  return null;
}
