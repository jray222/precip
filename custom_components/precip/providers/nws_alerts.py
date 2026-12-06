"""NWS Active Alerts API provider (US)."""

from __future__ import annotations

from urllib.parse import urlparse

import aiohttp

from ..analysis.severity import AlertSummary
from ..const import USER_AGENT

NWS_ALERTS_BASE = "https://api.weather.gov/alerts/active"

HIGH_PRIORITY_WARNING_KEYWORDS = (
    "tornado warning",
    "severe thunderstorm warning",
    "flash flood warning",
    "winter storm warning",
    "ice storm warning",
    "blizzard warning",
    "snow squall warning",
)


def sanitize_weather_gov_url(raw_url: str | None) -> str | None:
    """Strictly allow only clean https://*.weather.gov or https://weather.gov links (§13)."""
    if not raw_url or not isinstance(raw_url, str):
        return None
    cleaned = raw_url.strip()
    if "\\" in cleaned:
        return None
    parsed = urlparse(cleaned)
    if (
        parsed.username is not None
        or parsed.password is not None
        or parsed.port not in (None, 443)
    ):
        return None
    host = (parsed.hostname or "").lower().rstrip(".")
    if parsed.scheme == "https" and (
        host == "weather.gov" or host.endswith(".weather.gov")
    ):
        return cleaned
    return None


async def fetch_nws_alerts(
    session: aiohttp.ClientSession,
    latitude: float,
    longitude: float,
) -> list[AlertSummary]:
    """Fetch active NWS alerts for a geographic point."""
    url = f"{NWS_ALERTS_BASE}?point={latitude:.4f},{longitude:.4f}"
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "application/geo+json",
    }
    timeout = aiohttp.ClientTimeout(total=15.0)
    try:
        async with session.get(
            url, headers=headers, timeout=timeout, allow_redirects=False
        ) as resp:
            if resp.status >= 400:
                raise RuntimeError(f"NWS Alerts HTTP {resp.status}")
            payload = await resp.json()
    except aiohttp.ClientError as err:
        raise RuntimeError(f"NWS Alerts network error ({type(err).__name__})") from None

    features = payload.get("features") or []
    alerts: list[AlertSummary] = []

    for feat in features:
        props = feat.get("properties") or {}
        status = (props.get("status") or "").lower()
        if status and status != "actual":
            continue

        event = str(props.get("event") or "Weather Alert").strip()
        alert_id = str(props.get("id") or feat.get("id") or event)
        severity = str(props.get("severity") or "Unknown")
        ev_lower = event.lower()
        is_warning = any(k in ev_lower for k in HIGH_PRIORITY_WARNING_KEYWORDS) or (
            "warning" in ev_lower and severity.lower() in ("extreme", "severe")
        )

        web_url = sanitize_weather_gov_url(props.get("web")) or "https://www.weather.gov"

        alerts.append(
            AlertSummary(
                alert_id=alert_id,
                event=event,
                severity=severity,
                certainty=str(props.get("certainty") or ""),
                urgency=str(props.get("urgency") or ""),
                headline=str(props.get("headline") or event)[:240],
                description=str(props.get("description") or "")[:1500],
                expires=props.get("expires") or props.get("ends"),
                url=web_url,
                is_warning=is_warning,
            )
        )

    return alerts
