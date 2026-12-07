"""Diagnostics support for Precip with strict API key and coordinate redaction (§9, §13)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.diagnostics import async_redact_data
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import (
    CONF_AI_API_KEY,
    CONF_AI_BASE_URL,
    CONF_LATITUDE,
    CONF_LONGITUDE,
    CONF_OWM_API_KEY,
    DOMAIN,
)
from .coordinator import PrecipDataUpdateCoordinator

TO_REDACT = {
    CONF_OWM_API_KEY,
    CONF_AI_API_KEY,
    CONF_AI_BASE_URL,
    CONF_LATITUDE,
    CONF_LONGITUDE,
    "api_key",
    "latitude",
    "longitude",
}


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict[str, Any]:
    """Return redacted diagnostics for a Precip config entry."""
    coordinator: PrecipDataUpdateCoordinator | None = hass.data.get(DOMAIN, {}).get(
        entry.entry_id
    )

    diag: dict[str, Any] = {
        "entry": {
            "title": entry.title,
            "data": async_redact_data(dict(entry.data), TO_REDACT),
            "options": async_redact_data(dict(entry.options), TO_REDACT),
        },
    }

    if coordinator and coordinator.data:
        snap = coordinator.data
        diag["runtime"] = {
            "phase": snap.phase,
            "event_id": snap.event_id,
            "unit_system": snap.unit_system,
            "tile_cache_entries": len(coordinator.tile_cache),
            "provider_health": snap.provider_health,
            "provider_errors": snap.provider_errors,
            "lightning": {
                "probability": snap.lightning.probability,
                "risk_level": snap.lightning.risk_level,
                "strikes_in_watch": snap.lightning.strikes_in_watch,
                "strikes_in_alert": snap.lightning.strikes_in_alert,
                "closest_km": snap.lightning.closest_km,
                "trend": snap.lightning.trend,
                "source_online": snap.lightning.source_online,
            },
            "consensus": {
                "present": snap.consensus.present,
                "at_home": snap.consensus.at_home,
                "eta_minutes": snap.consensus.eta_minutes,
                "duration_minutes": snap.consensus.duration_minutes,
                "peak_dbz": snap.consensus.peak_dbz,
                "bearing_deg": snap.consensus.bearing_deg,
                "speed_kmh": snap.consensus.speed_kmh,
                "confidence": snap.consensus.confidence,
                "disagreement": snap.consensus.disagreement,
                "independent_agree_count": snap.consensus.independent_agree_count,
            },
            "forecast": {
                "severity": snap.forecast.severity,
                "severity_label": snap.forecast.severity_label,
                "hazards": snap.forecast.hazards,
                "headline": snap.forecast.headline,
                "ai_used": snap.forecast.ai_used,
                "ai_model": snap.forecast.ai_model,
            },
            "ai_usage_today": {
                "calls": snap.ai_calls_today,
                "input_tokens": snap.ai_input_tokens_today,
                "output_tokens": snap.ai_output_tokens_today,
                "cost_usd": snap.ai_cost_today,
            },
            "recent_notifications": [
                {
                    "kind": n.kind,
                    "tag": n.tag,
                    "message": n.message,
                }
                for n in coordinator.notify_engine.history[-10:]
            ],
        }

    return diag
