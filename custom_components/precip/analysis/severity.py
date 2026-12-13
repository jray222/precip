"""Deterministic 0-5 storm severity and hazard estimation (Midwest US winter & convective aware)."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime

from ..const import SEVERITY_LABELS, VALID_HAZARDS
from .units import format_distance, format_speed


@dataclass
class AlertSummary:
    """Normalized NWS active alert summary."""

    alert_id: str
    event: str
    severity: str  # Extreme, Severe, Moderate, Minor, Unknown
    certainty: str = ""
    urgency: str = ""
    headline: str = ""
    description: str = ""
    expires: str | None = None
    url: str | None = None
    is_warning: bool = False


@dataclass
class NumericEnvironment:
    """Supporting numeric weather signals from Open-Meteo."""

    online: bool = False
    temperature_c: float | None = None
    dewpoint_c: float | None = None
    precip_next_hour_mm: float = 0.0
    snowfall_next_hour_cm: float = 0.0
    freezing_rain_mm: float = 0.0
    wind_gusts_kmh: float = 0.0
    cape_j_kg: float = 0.0
    lifted_index: float | None = None
    convective_inhibition: float | None = None
    lightning_potential: float | None = None
    weather_code: int | None = None
    precip_type: str = "rain"  # "rain" | "snow" | "freezing_rain" | "mix"
    hourly_temps_c: list[tuple[datetime, float]] = field(default_factory=list)


@dataclass
class SeverityAssessment:
    """Output of deterministic 0-5 severity scoring."""

    severity: int
    severity_label: str
    severity_reasons: list[str] = field(default_factory=list)
    hazards: list[str] = field(default_factory=list)
    nws_floor: int = 0
    precip_type: str = "rain"


DANGEROUS_WARNINGS = (
    "tornado warning",
    "flash flood warning",
    "ice storm warning",
    "blizzard warning",
    "PDS",
    "snow squall warning",
)

SEVERE_ALERTS = (
    "severe thunderstorm warning",
    "severe thunderstorm watch",
    "tornado watch",
    "winter storm warning",
    "flood warning",
    "freezing rain advisory",
    "winter weather advisory",
)


def classify_precip_type(env: NumericEnvironment | None, peak_dbz: float) -> str:
    """Best-effort precipitation type classification from Open-Meteo environment."""
    if env is None or not env.online:
        return "rain"

    # WMO weather codes: 56/57 freezing drizzle, 66/67 freezing rain
    if env.freezing_rain_mm > 0.0 or env.weather_code in (56, 57, 66, 67):
        return "freezing_rain"
    if env.precip_type == "freezing_rain":
        return "freezing_rain"

    if env.temperature_c is not None:
        if env.temperature_c <= -1.0 or (env.snowfall_next_hour_cm > 0.05 and env.temperature_c <= 0.5):
            return "snow"
        if -1.0 < env.temperature_c <= 1.2 and (
            env.snowfall_next_hour_cm > 0.0 or peak_dbz >= 20.0
        ):
            # Sub-freezing wet-bulb / borderline sleet-freezing mix
            if env.dewpoint_c is not None and env.dewpoint_c <= -0.5 and env.temperature_c <= 0.0:
                return "snow"
            return "mix"

    if env.snowfall_next_hour_cm > 0.1:
        return "snow"
    return "rain"


def estimate_severity(
    *,
    peak_dbz: float,
    mean_dbz: float,
    echo_coverage_fraction: float,
    speed_kmh: float,
    present: bool,
    env: NumericEnvironment | None = None,
    nws_alerts: list[AlertSummary] | None = None,
    unit_system: str = "metric",
    lightning_in_alert: int = 0,
    lightning_closest_km: float | None = None,
    lightning_probability: int = 0,
) -> SeverityAssessment:
    """Compute deterministic 0-5 severity score, reasons, hazards, and NWS floor."""
    alerts = nws_alerts or []
    reasons: list[str] = []
    hazards: list[str] = []

    def add_hazard(h: str) -> None:
        if h in VALID_HAZARDS and h not in hazards:
            hazards.append(h)

    precip_type = classify_precip_type(env, peak_dbz)
    score = 0
    nws_floor = 0

    # 1. Base radar reflectivity along projected home path
    if present or peak_dbz >= 20.0:
        if peak_dbz >= 60.0:
            score = max(score, 5)
            reasons.append(f"{round(peak_dbz)} dBZ extreme core on path")
            add_hazard("hail")
            add_hazard("heavy_rain")
        elif peak_dbz >= 55.0:
            score = max(score, 4)
            reasons.append(f"{round(peak_dbz)} dBZ core on path (hail likely)")
            add_hazard("hail")
            add_hazard("heavy_rain")
        elif peak_dbz >= 45.0:
            score = max(score, 3)
            reasons.append(f"{round(peak_dbz)} dBZ heavy core on path")
            add_hazard("heavy_rain")
        elif peak_dbz >= 35.0:
            score = max(score, 2)
            reasons.append(f"{round(peak_dbz)} dBZ moderate precip")
        elif peak_dbz >= 20.0:
            score = max(score, 1)
            reasons.append(f"{round(peak_dbz)} dBZ light precip")

    # 2. Storm speed & organized convective line/bow signature
    if present and peak_dbz >= 30.0 and speed_kmh > 50.0:
        score = max(score, 3)
        reasons.append(f"fast mover ({format_speed(speed_kmh, unit_system)})")
        add_hazard("wind")
        if peak_dbz >= 48.0 and echo_coverage_fraction >= 0.12 and speed_kmh >= 65.0:
            score = max(score, 4)
            reasons.append("organized fast convective line")

    # 3. Winter precipitation (Midwest first-class rules)
    has_precip_signal = present or peak_dbz >= 20.0 or (
        env is not None
        and (env.freezing_rain_mm > 0.05 or env.snowfall_next_hour_cm > 0.05)
    )
    if has_precip_signal:
        if precip_type == "freezing_rain":
            # Spec §8b & §12: Freezing rain is NEVER below 3
            score = max(score, 3)
            add_hazard("ice")
            if (env and env.freezing_rain_mm >= 2.5) or peak_dbz >= 40.0:
                score = max(score, 4)
                reasons.append("significant ice accumulation likely")
            else:
                reasons.append("freezing rain / icing risk")
        elif precip_type == "snow":
            add_hazard("snow")
            if peak_dbz >= 38.0 or (env and env.snowfall_next_hour_cm >= 3.0):
                score = max(score, 4)
                reasons.append("heavy snow band")
            elif peak_dbz >= 28.0 or (env and env.snowfall_next_hour_cm >= 1.0):
                score = max(score, 3)
                reasons.append("moderate snow")
            elif peak_dbz >= 18.0 or (env and env.snowfall_next_hour_cm > 0.05):
                score = max(score, 2)
                reasons.append("light snow")
        elif precip_type == "mix":
            add_hazard("snow")
            if peak_dbz >= 32.0:
                score = max(score, 3)
                add_hazard("ice")
                reasons.append("wintry mix")
            elif peak_dbz >= 20.0:
                score = max(score, 2)
                reasons.append("light wintry mix")

    # 4. Supporting Open-Meteo convective / hydro / wind signals
    if env is not None and env.online and (present or peak_dbz >= 25.0):
        if env.wind_gusts_kmh >= 75.0:
            score = max(score, 4)
            add_hazard("wind")
            reasons.append(f"gusts ~{format_speed(env.wind_gusts_kmh, unit_system)}")
        elif env.wind_gusts_kmh >= 55.0 and score >= 2:
            score = max(score, 3)
            add_hazard("wind")
            reasons.append(f"gusty winds (~{format_speed(env.wind_gusts_kmh, unit_system)})")

        if env.cape_j_kg >= 1500.0 and peak_dbz >= 35.0:
            add_hazard("lightning")
            if env.cape_j_kg >= 2500.0 and peak_dbz >= 45.0:
                score = max(score, 4)
                reasons.append(f"high instability (CAPE {round(env.cape_j_kg)} J/kg)")

        if env.precip_next_hour_mm >= 25.0 or (mean_dbz >= 45.0 and echo_coverage_fraction >= 0.25):
            add_hazard("flooding")
            add_hazard("heavy_rain")
            score = max(score, 4)
            reasons.append("heavy rainfall rate / ponding risk")

    # 4b. Active lightning strike tracking & high lightning probability
    if lightning_in_alert > 0:
        add_hazard("lightning")
        score = max(score, 3)
        dist_txt = (
            f" ({format_distance(lightning_closest_km, unit_system)} away)"
            if lightning_closest_km is not None
            else ""
        )
        reasons.append(f"lightning strikes in alert radius{dist_txt}")
    elif lightning_probability >= 55:
        add_hazard("lightning")
        if present:
            score = max(score, 2)

    # 5. NWS Active Alerts for the point (set un-lowerable floor of 4-5 for warnings)
    for alert in alerts:
        ev_lower = alert.event.lower()
        if any(tok.lower() in ev_lower for tok in DANGEROUS_WARNINGS):
            nws_floor = max(nws_floor, 5)
            score = max(score, 5)
            reasons.append(alert.event)
            if "tornado" in ev_lower:
                add_hazard("tornado")
                add_hazard("wind")
            elif "flood" in ev_lower:
                add_hazard("flooding")
                add_hazard("heavy_rain")
            elif "ice" in ev_lower:
                add_hazard("ice")
            elif "blizzard" in ev_lower or "snow" in ev_lower:
                add_hazard("snow")
                add_hazard("wind")
        elif any(tok in ev_lower for tok in SEVERE_ALERTS) or alert.is_warning:
            floor_val = 4 if ("warning" in ev_lower or "severe thunderstorm watch" in ev_lower or "tornado watch" in ev_lower) else 3
            if alert.is_warning:
                nws_floor = max(nws_floor, 4)
            score = max(score, floor_val)
            reasons.append(alert.event)
            if "thunderstorm" in ev_lower:
                add_hazard("wind")
                add_hazard("hail")
                add_hazard("lightning")
            elif "tornado" in ev_lower:
                add_hazard("tornado")
            elif "flood" in ev_lower:
                add_hazard("flooding")
            elif "ice" in ev_lower or "freezing" in ev_lower:
                add_hazard("ice")
            elif "winter" in ev_lower or "snow" in ev_lower:
                add_hazard("snow")

    score = max(nws_floor, min(5, score))
    if score == 0 and not reasons:
        reasons.append("no significant echoes on path")

    # Deduplicate reasons while preserving order
    dedup_reasons: list[str] = []
    for r in reasons:
        if r not in dedup_reasons:
            dedup_reasons.append(r)

    return SeverityAssessment(
        severity=score,
        severity_label=SEVERITY_LABELS[score],
        severity_reasons=dedup_reasons[:5],
        hazards=hazards,
        nws_floor=nws_floor,
        precip_type=precip_type,
    )
