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
  motion?: string;
  motion_bearing?: number | null;
  motion_speed_kmh?: number;
  confidence?: number;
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
}

export interface PrecipCardConfig {
  type: string;
  entity?: string;
  compact?: boolean;
  show_radar?: boolean;
  show_sources?: boolean;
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
