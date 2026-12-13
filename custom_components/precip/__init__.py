"""Precip: AI Radar Nowcast custom integration for Home Assistant."""

from __future__ import annotations

import logging
from datetime import timedelta

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import Event, HomeAssistant, ServiceCall, callback
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.event import async_track_time_change

from .const import (
    ACTION_SNOOZE,
    CONF_UPDATE_INTERVAL_MIN,
    DEFAULT_SNOOZE_HOURS,
    DEFAULT_UPDATE_INTERVAL_MIN,
    DOMAIN,
    PLATFORMS,
    SERVICE_ANALYZE_NOW,
    SERVICE_BENCHMARK_AI,
    SERVICE_SNOOZE,
    SERVICE_UNSNOOZE,
)
from .coordinator import PrecipDataUpdateCoordinator
from .frontend import async_setup_frontend, async_unload_frontend
from .websocket_api import async_register_websocket_api

_LOGGER = logging.getLogger(__name__)

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

ANALYZE_NOW_SCHEMA = vol.Schema(
    {
        vol.Optional("force_ai", default=False): cv.boolean,
    }
)

SNOOZE_SCHEMA = vol.Schema(
    {
        vol.Optional("duration", default=DEFAULT_SNOOZE_HOURS): vol.All(
            vol.Coerce(float), vol.Range(min=0.25, max=24.0)
        ),
    }
)

BENCHMARK_SCHEMA = vol.Schema(
    {
        vol.Optional("max_events", default=5): vol.All(
            vol.Coerce(int), vol.Range(min=1, max=20)
        ),
    }
)


def _iter_coordinators(hass: HomeAssistant) -> list[PrecipDataUpdateCoordinator]:
    return [
        val
        for val in hass.data.get(DOMAIN, {}).values()
        if isinstance(val, PrecipDataUpdateCoordinator)
    ]


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Precip from a config entry."""
    hass.data.setdefault(DOMAIN, {})

    await async_setup_frontend(hass)
    async_register_websocket_api(hass)

    coordinator = PrecipDataUpdateCoordinator(hass, entry)
    await coordinator.notify_engine.async_load()
    await coordinator.async_config_entry_first_refresh()

    hass.data[DOMAIN][entry.entry_id] = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    entry.async_on_unload(entry.add_update_listener(_async_update_options))

    # Listen for mobile_app actionable notification button ("Snooze this storm")
    async def _handle_mobile_action(event: Event) -> None:
        if event.data.get("action") == ACTION_SNOOZE:
            await coordinator.notify_engine.async_snooze(DEFAULT_SNOOZE_HOURS)
            coordinator.async_update_listeners()

    entry.async_on_unload(
        hass.bus.async_listen("mobile_app_notification_action", _handle_mobile_action)
    )

    @callback
    def _handle_scheduled_high_check(_now) -> None:
        hass.async_create_task(coordinator.async_request_refresh())

    for check_hour in (6, 20):
        entry.async_on_unload(
            async_track_time_change(
                hass,
                _handle_scheduled_high_check,
                hour=check_hour,
                minute=0,
                second=0,
            )
        )

    _async_register_services(hass)
    return True


async def _async_update_options(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Handle options flow updates without requiring a Home Assistant restart."""
    coordinator: PrecipDataUpdateCoordinator | None = hass.data.get(DOMAIN, {}).get(
        entry.entry_id
    )
    if coordinator is not None:
        interval_min = int(
            coordinator.config.get(CONF_UPDATE_INTERVAL_MIN, DEFAULT_UPDATE_INTERVAL_MIN)
        )
        coordinator.update_interval = timedelta(minutes=max(5, min(60, interval_min)))
    await hass.config_entries.async_reload(entry.entry_id)


def _async_register_services(hass: HomeAssistant) -> None:
    """Register Precip domain services once."""
    if hass.services.has_service(DOMAIN, SERVICE_ANALYZE_NOW):
        return

    async def _handle_analyze_now(call: ServiceCall) -> None:
        force_ai = bool(call.data.get("force_ai", False))
        for coord in _iter_coordinators(hass):
            await coord.async_analyze_now(force_ai=force_ai)

    async def _handle_snooze(call: ServiceCall) -> None:
        hours = float(call.data.get("duration", DEFAULT_SNOOZE_HOURS))
        for coord in _iter_coordinators(hass):
            await coord.notify_engine.async_snooze(duration_hours=hours)
            if coord.data is not None:
                coord.data.snoozed_until_utc = coord.notify_engine.snoozed_until_utc
            coord.async_update_listeners()

    async def _handle_unsnooze(call: ServiceCall) -> None:
        for coord in _iter_coordinators(hass):
            await coord.notify_engine.async_unsnooze()
            if coord.data is not None:
                coord.data.snoozed_until_utc = None
            coord.async_update_listeners()

    async def _handle_benchmark_ai(call: ServiceCall) -> None:
        max_events = int(call.data.get("max_events", 5))
        for coord in _iter_coordinators(hass):
            await coord.async_benchmark_ai(max_events=max_events)

    hass.services.async_register(
        DOMAIN, SERVICE_ANALYZE_NOW, _handle_analyze_now, schema=ANALYZE_NOW_SCHEMA
    )
    hass.services.async_register(
        DOMAIN, SERVICE_SNOOZE, _handle_snooze, schema=SNOOZE_SCHEMA
    )
    hass.services.async_register(DOMAIN, SERVICE_UNSNOOZE, _handle_unsnooze)
    hass.services.async_register(
        DOMAIN, SERVICE_BENCHMARK_AI, _handle_benchmark_ai, schema=BENCHMARK_SCHEMA
    )


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a Precip config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
        if not _iter_coordinators(hass):
            async_unload_frontend(hass)
            for svc in (
                SERVICE_ANALYZE_NOW,
                SERVICE_SNOOZE,
                SERVICE_UNSNOOZE,
                SERVICE_BENCHMARK_AI,
            ):
                hass.services.async_remove(DOMAIN, svc)
    return unload_ok
