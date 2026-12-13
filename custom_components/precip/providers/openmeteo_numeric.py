"""Open-Meteo 15-minute numeric precipitation & thermodynamic environment cross-check."""

from __future__ import annotations

from datetime import UTC, datetime
from urllib.parse import urlencode

import aiohttp

from ..analysis.consensus import ProviderVote
from ..analysis.palette import mmh_to_dbz
from ..analysis.severity import NumericEnvironment
from ..const import PROVIDER_INFO, PROVIDER_OPENMETEO, PROVIDER_WEIGHTS, USER_AGENT

OPENMETEO_URL = "https://api.open-meteo.com/v1/forecast"


def _parse_local_or_utc(ts_str: str) -> datetime | None:
    try:
        cleaned = ts_str.replace("Z", "+00:00")
        dt = datetime.fromisoformat(cleaned)
        if dt.tzinfo is None:
            return dt.replace(tzinfo=UTC)
        return dt.astimezone(UTC)
    except ValueError:
        return None


async def fetch_openmeteo_numeric(
    session: aiohttp.ClientSession,
    latitude: float,
    longitude: float,
    now_utc: datetime | None = None,
) -> tuple[ProviderVote, NumericEnvironment]:
    """Fetch 15-minute numeric precipitation + hourly winter/convective environment."""
    ref_utc = now_utc or datetime.now(tz=UTC)
    params = {
        "latitude": f"{latitude:.4f}",
        "longitude": f"{longitude:.4f}",
        "minutely_15": "precipitation,snowfall,freezing_rain,weather_code,lightning_potential",
        "hourly": "temperature_2m,dew_point_2m,wind_gusts_10m,cape,lifted_index,convective_inhibition",
        "past_minutely_15": "2",
        "forecast_minutely_15": "8",
        "forecast_hours": "48",
        "timezone": "GMT",
    }
    url = f"{OPENMETEO_URL}?{urlencode(params)}"
    timeout = aiohttp.ClientTimeout(total=15.0)

    try:
        async with session.get(
            url,
            headers={"User-Agent": USER_AGENT},
            timeout=timeout,
            allow_redirects=False,
        ) as resp:
            if resp.status >= 400:
                raise RuntimeError(f"Open-Meteo HTTP {resp.status}")
            data = await resp.json()
    except aiohttp.ClientError as err:
        raise RuntimeError(f"Open-Meteo network error ({type(err).__name__})") from None

    m15 = data.get("minutely_15") or {}
    times_raw: list[str] = m15.get("time") or []
    precip_vals: list[float] = [float(x or 0.0) for x in (m15.get("precipitation") or [])]
    snow_vals: list[float] = [float(x or 0.0) for x in (m15.get("snowfall") or [])]
    frzr_vals: list[float] = [float(x or 0.0) for x in (m15.get("freezing_rain") or [])]
    wcode_vals: list[int | None] = [
        int(x) if x is not None else None for x in (m15.get("weather_code") or [])
    ]
    lpi_vals: list[float | None] = [
        float(x) if x is not None else None
        for x in (m15.get("lightning_potential") or [])
    ]

    # Filter future / current 15-min slots within [-10 min, +120 min]
    future_slots: list[tuple[int, float, float, float, int | None]] = []
    for idx, t_str in enumerate(times_raw):
        dt = _parse_local_or_utc(t_str)
        if dt is None:
            continue
        offset_min = int(round((dt - ref_utc).total_seconds() / 60.0))
        if -10 <= offset_min <= 120:
            p_15m = precip_vals[idx] if idx < len(precip_vals) else 0.0
            s_15m = snow_vals[idx] if idx < len(snow_vals) else 0.0
            fz_15m = frzr_vals[idx] if idx < len(frzr_vals) else 0.0
            wc = wcode_vals[idx] if idx < len(wcode_vals) else None
            future_slots.append((max(0, offset_min), p_15m, s_15m, fz_15m, wc))

    # Convert 15-min accumulated mm -> mm/h rate (* 4.0) -> equivalent dBZ
    wet_slots: list[tuple[int, float]] = []
    for offset_min, p_15m, s_15m, fz_15m, _ in future_slots:
        rate_mm_h = max(p_15m, fz_15m, s_15m * 1.0) * 4.0
        eq_dbz = mmh_to_dbz(rate_mm_h)
        if eq_dbz >= 20.0 or p_15m >= 0.15 or fz_15m >= 0.05 or s_15m >= 0.05:
            wet_slots.append((offset_min, max(eq_dbz, 22.0)))

    present = len(wet_slots) > 0
    at_home = any(t <= 10 for t, _ in wet_slots)
    eta_minutes: int | None = 0 if at_home else (wet_slots[0][0] if wet_slots else None)
    duration_minutes: int | None = (len(wet_slots) * 15) if wet_slots else None
    end_minutes: int | None = (
        (eta_minutes or 0) + (duration_minutes or 15) if wet_slots else None
    )
    peak_dbz = max((d for _, d in wet_slots), default=0.0)
    mean_dbz = (
        sum(d for _, d in wet_slots) / len(wet_slots) if wet_slots else 0.0
    )

    # Hourly thermodynamic / wind signals
    hourly = data.get("hourly") or {}
    hourly_times_raw: list[str] = hourly.get("time") or []
    hourly_temps_raw: list[float | None] = hourly.get("temperature_2m") or []
    hourly_temps_c: list[tuple[datetime, float]] = []
    for idx, t_str in enumerate(hourly_times_raw):
        if idx >= len(hourly_temps_raw) or hourly_temps_raw[idx] is None:
            continue
        dt = _parse_local_or_utc(t_str)
        if dt is not None:
            hourly_temps_c.append((dt, float(hourly_temps_raw[idx])))

    temps = [x for x in hourly_temps_raw if x is not None]
    dews = [x for x in (hourly.get("dew_point_2m") or []) if x is not None]
    gusts = [float(x or 0.0) for x in (hourly.get("wind_gusts_10m") or [])]
    capes = [float(x or 0.0) for x in (hourly.get("cape") or [])]
    lifted_indices = [float(x) for x in (hourly.get("lifted_index") or []) if x is not None]
    cins = [float(x) for x in (hourly.get("convective_inhibition") or []) if x is not None]
    valid_lpi = [x for x in lpi_vals if x is not None]

    next_hour_slots = [s for s in future_slots if 0 <= s[0] <= 60]
    precip_1h = sum(s[1] for s in next_hour_slots)
    snow_1h = sum(s[2] for s in next_hour_slots)
    frzr_1h = sum(s[3] for s in next_hour_slots)
    primary_wcode = next((s[4] for s in next_hour_slots if s[4] is not None), None)

    temp_c = float(temps[0]) if temps else None
    dew_c = float(dews[0]) if dews else None

    if frzr_1h > 0.0 or primary_wcode in (56, 57, 66, 67):
        p_type = "freezing_rain"
    elif snow_1h > 0.05 or (temp_c is not None and temp_c <= 0.0):
        p_type = "snow"
    else:
        p_type = "rain"

    env = NumericEnvironment(
        online=True,
        temperature_c=temp_c,
        dewpoint_c=dew_c,
        precip_next_hour_mm=round(precip_1h, 2),
        snowfall_next_hour_cm=round(snow_1h, 2),
        freezing_rain_mm=round(frzr_1h, 2),
        wind_gusts_kmh=round(max(gusts[:2], default=0.0), 1),
        cape_j_kg=round(max(capes[:2], default=0.0), 0),
        lifted_index=round(min(lifted_indices[:2]), 1) if lifted_indices else None,
        convective_inhibition=round(min(cins[:2]), 1) if cins else None,
        lightning_potential=round(max(valid_lpi), 2) if valid_lpi else None,
        weather_code=primary_wcode,
        precip_type=p_type,
        hourly_temps_c=hourly_temps_c,
    )

    vote = ProviderVote(
        key=PROVIDER_OPENMETEO,
        name=PROVIDER_INFO[PROVIDER_OPENMETEO]["name"],
        weight=PROVIDER_WEIGHTS[PROVIDER_OPENMETEO],
        online=True,
        is_radar=False,
        precip_in_watch=present,
        present=present,
        at_home=at_home,
        eta_minutes=eta_minutes,
        duration_minutes=duration_minutes,
        end_minutes=end_minutes,
        peak_dbz=round(peak_dbz, 1),
        mean_dbz=round(mean_dbz, 1),
        last_frame_iso=ref_utc.isoformat(),
    )
    return vote, env
