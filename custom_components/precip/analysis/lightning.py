"""Lightning strike tracking and thunderstorm/lightning probability assessment."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime

from .severity import AlertSummary, NumericEnvironment

LIGHTNING_RISK_LEVELS = ("none", "low", "moderate", "high", "extreme")


@dataclass
class LightningCell:
    """Single detected lightning strike cell inside the watch radius."""

    x_frac: float  # 0.0 (west) .. 1.0 (east)
    y_frac: float  # 0.0 (north) .. 1.0 (south)
    distance_km: float
    bearing_deg: float
    bearing_cardinal: str
    intensity: float  # 0.0 .. 1.0 relative strike density


@dataclass
class LightningObservation:
    """Observed recent lightning strike activity from a lightning detection feed."""

    online: bool = False
    strikes_in_watch: int = 0
    strikes_in_alert: int = 0
    closest_km: float | None = None
    closest_bearing_deg: float | None = None
    closest_bearing_cardinal: str | None = None
    trend: str = "none"  # "none" | "increasing" | "steady" | "decreasing"
    last_strike_utc: datetime | None = None
    frame_utc: datetime | None = None
    cells: list[LightningCell] = field(default_factory=list)


@dataclass
class LightningAssessment:
    """Combined real-time strike tracking and lightning probability (0-100%)."""

    probability: int = 0
    risk_level: str = "none"  # "none" | "low" | "moderate" | "high" | "extreme"
    strikes_in_watch: int = 0
    strikes_in_alert: int = 0
    closest_km: float | None = None
    closest_bearing_deg: float | None = None
    closest_bearing_cardinal: str | None = None
    trend: str = "none"
    last_strike_utc: datetime | None = None
    source_online: bool = False
    reasons: list[str] = field(default_factory=list)
    cells: list[LightningCell] = field(default_factory=list)


def _angle_diff_deg(a: float, b: float) -> float:
    """Smallest angular difference in degrees [0, 180]."""
    diff = abs((a - b) % 360.0)
    return 360.0 - diff if diff > 180.0 else diff


def probability_to_risk_level(probability: int) -> str:
    """Map 0-100% lightning probability to categorical risk level."""
    if probability <= 0:
        return "none"
    if probability < 25:
        return "low"
    if probability < 55:
        return "moderate"
    if probability < 80:
        return "high"
    return "extreme"


def assess_lightning(
    *,
    observation: LightningObservation | None = None,
    env: NumericEnvironment | None = None,
    peak_dbz: float = 0.0,
    present: bool = False,
    precip_in_watch: bool = False,
    storm_bearing_deg: float | None = None,
    alert_radius_km: float = 25.0,
    watch_radius_km: float = 80.0,
    nws_alerts: list[AlertSummary] | None = None,
) -> LightningAssessment:
    """Compute lightning probability (0-100%) and unified strike tracking summary.

    Combines:
    1. Live detected lightning strike cells (NOAA nowCOAST NLDN/GLD360).
    2. Open-Meteo thunderstorm WMO codes, lightning potential (LPI), CAPE, LI, and CIN.
    3. Radar convective core reflectivity (dBZ) in warm/unstable environments.
    4. Active NWS thunderstorm/tornado warnings and watches.
    """
    obs = observation or LightningObservation(online=False)
    alerts = nws_alerts or []
    prob = 0.0
    reasons: list[str] = []

    # 1. Observed lightning strikes (strongest direct evidence)
    if obs.online and obs.strikes_in_alert > 0:
        # Active lightning inside the alert radius
        base = 85.0 + min(13.0, obs.strikes_in_alert * 2.5)
        if obs.closest_km is not None and obs.closest_km <= 8.0:
            base = max(base, 95.0)
        prob = max(prob, base)
        reasons.append(f"{obs.strikes_in_alert} active strike cell(s) in alert radius")
    elif obs.online and obs.strikes_in_watch > 0:
        # Strikes detected inside watch radius: scale by proximity and approach geometry
        dist = obs.closest_km if obs.closest_km is not None else watch_radius_km
        span = max(1.0, watch_radius_km - alert_radius_km)
        proximity = max(0.0, min(1.0, 1.0 - (dist - alert_radius_km) / span))
        watch_prob = 40.0 + proximity * 35.0 + min(10.0, obs.strikes_in_watch * 1.5)

        # Boost if storm motion is moving from the strike bearing toward home
        if storm_bearing_deg is not None and obs.closest_bearing_deg is not None:
            # Direction FROM strike TO home is opposite of bearing FROM home TO strike
            toward_home_deg = (obs.closest_bearing_deg + 180.0) % 360.0
            if _angle_diff_deg(storm_bearing_deg, toward_home_deg) <= 50.0:
                watch_prob += 12.0
                reasons.append("nearby lightning tracking toward home")

        prob = max(prob, min(90.0, watch_prob))
        if not any("lightning" in r for r in reasons):
            reasons.append(f"{obs.strikes_in_watch} strike cell(s) within watch radius")

    # 2. Open-Meteo thunderstorm / thermodynamic instability signals
    is_cold_snow = bool(
        env is not None
        and env.online
        and env.temperature_c is not None
        and env.temperature_c <= 0.0
        and env.precip_type == "snow"
    )
    if env is not None and env.online:
        # WMO thunderstorm codes: 95 (thunderstorm), 96/99 (thunderstorm with hail)
        if env.weather_code in (96, 99):
            prob = max(prob, 75.0)
            reasons.append("thunderstorm with hail forecast")
        elif env.weather_code == 95:
            prob = max(prob, 60.0)
            reasons.append("thunderstorm forecast")

        # Lightning Potential Index (LPI, J/kg) when provided by high-res model
        if env.lightning_potential is not None and env.lightning_potential > 0.0:
            lpi_score = min(65.0, 15.0 + math.log1p(env.lightning_potential) * 22.0)
            prob = max(prob, lpi_score)
            if env.lightning_potential >= 1.0:
                reasons.append(f"elevated lightning potential ({env.lightning_potential:.1f})")

        # CAPE + Lifted Index + CIN thermodynamic convective potential
        cape = max(0.0, float(env.cape_j_kg or 0.0))
        cin = abs(float(env.convective_inhibition)) if env.convective_inhibition is not None else 0.0
        li = env.lifted_index

        if cape >= 200.0 and not is_cold_snow:
            # Base instability score from CAPE
            if cape >= 2500.0:
                thermo = 55.0
            elif cape >= 1500.0:
                thermo = 42.0
            elif cape >= 800.0:
                thermo = 28.0
            elif cape >= 400.0:
                thermo = 16.0
            else:
                thermo = 8.0

            # Negative lifted index strengthens convective likelihood
            if li is not None:
                if li <= -6.0:
                    thermo += 15.0
                elif li <= -3.0:
                    thermo += 8.0
                elif li >= 2.0:
                    thermo *= 0.5

            # Strong convective cap (CIN) suppresses initiation unless radar already shows storms
            if cin >= 150.0 and not present:
                thermo *= 0.55
            elif cin >= 75.0 and not present:
                thermo *= 0.75

            # Without precipitation or echoes nearby, thermodynamic instability alone is capped
            if not present and not precip_in_watch:
                thermo = min(thermo, 30.0)
            elif present:
                thermo += 12.0

            if thermo >= 15.0:
                prob = max(prob, min(80.0, thermo))
                if cape >= 1000.0:
                    reasons.append(f"convective instability (CAPE {round(cape)} J/kg)")

    # 3. Radar reflectivity convective core signature (warm/unknown temp)
    if (present or precip_in_watch) and not is_cold_snow:
        if peak_dbz >= 55.0:
            radar_prob = 70.0 if present else 50.0
            prob = max(prob, radar_prob)
            reasons.append(f"intense {round(peak_dbz)} dBZ convective core")
        elif peak_dbz >= 48.0:
            radar_prob = 50.0 if present else 35.0
            prob = max(prob, radar_prob)
            reasons.append(f"strong {round(peak_dbz)} dBZ convective core")
        elif peak_dbz >= 42.0:
            radar_prob = 28.0 if present else 18.0
            prob = max(prob, radar_prob)

    # 4. Active NWS thunderstorm / tornado alerts
    for alert in alerts:
        ev = alert.event.lower()
        if "severe thunderstorm warning" in ev or "tornado warning" in ev:
            prob = max(prob, 90.0)
            reasons.append(alert.event)
        elif "severe thunderstorm watch" in ev or "tornado watch" in ev:
            prob = max(prob, 65.0)
            reasons.append(alert.event)
        elif "thunderstorm" in ev or "lightning" in alert.headline.lower():
            prob = max(prob, 55.0)
            reasons.append(alert.event)

    final_prob = max(0, min(100, int(round(prob))))
    risk_level = probability_to_risk_level(final_prob)

    # Deduplicate reasons preserving order
    dedup_reasons: list[str] = []
    for r in reasons:
        if r not in dedup_reasons:
            dedup_reasons.append(r)

    return LightningAssessment(
        probability=final_prob,
        risk_level=risk_level,
        strikes_in_watch=obs.strikes_in_watch,
        strikes_in_alert=obs.strikes_in_alert,
        closest_km=round(obs.closest_km, 1) if obs.closest_km is not None else None,
        closest_bearing_deg=(
            round(obs.closest_bearing_deg, 1)
            if obs.closest_bearing_deg is not None
            else None
        ),
        closest_bearing_cardinal=obs.closest_bearing_cardinal,
        trend=obs.trend if obs.strikes_in_watch > 0 else "none",
        last_strike_utc=obs.last_strike_utc,
        source_online=obs.online,
        reasons=dedup_reasons[:4],
        cells=obs.cells,
    )
