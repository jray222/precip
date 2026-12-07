"""WebSocket API commands for live Precip status subscriptions (§3, §9b)."""

from __future__ import annotations

from typing import Any

import voluptuous as vol
from homeassistant.components import websocket_api
from homeassistant.core import HomeAssistant, callback

from .analysis.units import km_to_mi
from .const import DOMAIN
from .coordinator import PrecipDataUpdateCoordinator


def _serialize_coordinator(coordinator: PrecipDataUpdateCoordinator) -> dict[str, Any]:
    snap = coordinator.data
    if snap is None:
        return {"ready": False}
    lt = snap.lightning
    return {
        "ready": True,
        "phase": snap.phase,
        "event_id": snap.event_id,
        "headline": snap.forecast.headline,
        "details": snap.forecast.details,
        "severity": snap.forecast.severity,
        "severity_label": snap.forecast.severity_label,
        "hazards": snap.forecast.hazards,
        "eta": snap.forecast.eta_minutes,
        "end_time": (
            snap.forecast.end_time_utc.isoformat()
            if snap.forecast.end_time_utc
            else None
        ),
        "end_uncertainty_min": snap.forecast.end_uncertainty_min,
        "unit_system": snap.unit_system,
        "motion": snap.motion_text,
        "motion_bearing": snap.consensus.bearing_deg,
        "motion_speed_kmh": snap.consensus.speed_kmh,
        "motion_speed_mph": round(km_to_mi(snap.consensus.speed_kmh), 1),
        "confidence": int(round(snap.forecast.confidence * 100)),
        "lightning": {
            "probability": lt.probability,
            "risk_level": lt.risk_level,
            "strikes_in_watch": lt.strikes_in_watch,
            "strikes_in_alert": lt.strikes_in_alert,
            "closest_km": lt.closest_km,
            "closest_mi": round(km_to_mi(lt.closest_km), 1) if lt.closest_km is not None else None,
            "closest_bearing": lt.closest_bearing_deg,
            "closest_direction": lt.closest_bearing_cardinal,
            "trend": lt.trend,
            "last_strike": lt.last_strike_utc.isoformat() if lt.last_strike_utc else None,
        },
        "last_update": snap.last_update_utc.isoformat(),
        "next_update": snap.next_update_utc.isoformat(),
        "snoozed_until": (
            snap.snoozed_until_utc.isoformat() if snap.snoozed_until_utc else None
        ),
    }


def _first_coordinator(hass: HomeAssistant) -> PrecipDataUpdateCoordinator | None:
    entries = hass.data.get(DOMAIN, {})
    for val in entries.values():
        if isinstance(val, PrecipDataUpdateCoordinator):
            return val
    return None


@websocket_api.websocket_command({vol.Required("type"): "precip/status"})
@callback
def ws_get_status(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Return current Precip snapshot."""
    coordinator = _first_coordinator(hass)
    if coordinator is None:
        connection.send_result(msg["id"], {"ready": False})
        return
    connection.send_result(msg["id"], _serialize_coordinator(coordinator))


@websocket_api.websocket_command({vol.Required("type"): "precip/subscribe"})
@callback
def ws_subscribe_status(
    hass: HomeAssistant,
    connection: websocket_api.ActiveConnection,
    msg: dict[str, Any],
) -> None:
    """Subscribe to live Precip coordinator updates."""
    coordinator = _first_coordinator(hass)
    if coordinator is None:
        connection.send_error(msg["id"], "not_loaded", "Precip is not loaded")
        return

    @callback
    def _push_update() -> None:
        connection.send_message(
            websocket_api.event_message(msg["id"], _serialize_coordinator(coordinator))
        )

    connection.subscriptions[msg["id"]] = coordinator.async_add_listener(_push_update)
    connection.send_result(msg["id"])
    _push_update()


@callback
def async_register_websocket_api(hass: HomeAssistant) -> None:
    """Register Precip websocket commands once."""
    if hass.data.get(f"{DOMAIN}_ws_registered"):
        return
    websocket_api.async_register_command(hass, ws_get_status)
    websocket_api.async_register_command(hass, ws_subscribe_status)
    hass.data[f"{DOMAIN}_ws_registered"] = True
