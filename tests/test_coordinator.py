"""Tests for PrecipCoordinator, entity IDs, AI gating, provider failure resilience, and diagnostics."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from unittest.mock import AsyncMock, patch

import numpy as np
from homeassistant.core import HomeAssistant, SupportsResponse
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.precip.analysis.consensus import ProviderVote
from custom_components.precip.analysis.severity import NumericEnvironment
from custom_components.precip.const import (
    AI_BACKEND_HA_AI_TASK,
    AI_BACKEND_NONE,
    CONF_AI_API_KEY,
    CONF_AI_BACKEND,
    CONF_LATITUDE,
    CONF_LONGITUDE,
    CONF_OWM_API_KEY,
    CONF_PROVIDERS,
    DOMAIN,
    PROVIDER_IEM_NEXRAD,
    PROVIDER_OPENMETEO,
    PROVIDER_RAINVIEWER,
)
from custom_components.precip.diagnostics import async_get_config_entry_diagnostics
from custom_components.precip.providers.base import RadarFrame


def _clear_frames(source: str) -> list[RadarFrame]:
    now = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)
    return [
        RadarFrame(
            timestamp=now - timedelta(minutes=10 - 5 * i),
            intensity_grid=np.zeros((256, 256), dtype=np.float32),
            source_key=source,
            raw_png_bytes=b"",
        )
        for i in range(3)
    ]


def _storm_frames(source: str) -> list[RadarFrame]:
    now = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)
    yy, xx = np.ogrid[:256, :256]
    frames: list[RadarFrame] = []
    for i in range(4):
        cx = 100.0 + i * 6.0
        cy = 156.0 - i * 6.0
        dist = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
        grid = np.where(dist < 24.0, 44.0, 0.0).astype(np.float32)
        frames.append(
            RadarFrame(
                timestamp=now - timedelta(minutes=(3 - i) * 5),
                intensity_grid=grid,
                source_key=source,
                raw_png_bytes=b"",
            )
        )
    return frames


async def test_coordinator_clear_gating_no_ai_call_and_provider_failure_resilience(
    hass: HomeAssistant,
) -> None:
    """When clear (even if one provider fails), entities update cleanly and AI is NEVER called (§2, §4, §12)."""
    ai_calls = 0

    async def _mock_ai_task(call) -> dict[str, Any]:
        nonlocal ai_calls
        ai_calls += 1
        return {"data": {"headline": "Should not be called"}}

    hass.services.async_register(
        "ai_task",
        "generate_data",
        _mock_ai_task,
        supports_response=SupportsResponse.ONLY,
    )

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Precip",
        data={
            CONF_LATITUDE: 41.88,
            CONF_LONGITUDE: -87.63,
            CONF_PROVIDERS: [PROVIDER_RAINVIEWER, PROVIDER_IEM_NEXRAD, PROVIDER_OPENMETEO],
            CONF_AI_BACKEND: AI_BACKEND_HA_AI_TASK,
            CONF_AI_API_KEY: "super-secret-key",
            CONF_OWM_API_KEY: "owm-secret",
        },
    )
    entry.add_to_hass(hass)

    clear_om = (
        ProviderVote(
            key=PROVIDER_OPENMETEO,
            name="Open-Meteo",
            weight=0.5,
            online=True,
            is_radar=False,
            present=False,
        ),
        NumericEnvironment(online=True, temperature_c=12.0),
    )

    # IEM raises TimeoutError while RainViewer + Open-Meteo succeed -> cycle MUST NOT fail!
    with patch(
        "custom_components.precip.providers.rainviewer.RainViewerProvider.async_get_frames",
        new=AsyncMock(return_value=_clear_frames(PROVIDER_RAINVIEWER)),
    ), patch(
        "custom_components.precip.providers.iem_nexrad.IEMNexradProvider.async_get_frames",
        new=AsyncMock(side_effect=TimeoutError("IEM timeout")),
    ), patch(
        "custom_components.precip.coordinator.fetch_openmeteo_numeric",
        new=AsyncMock(return_value=clear_om),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    # §2 MUST: Zero AI calls when sky is clear!
    assert ai_calls == 0

    # Verify all §9 entity IDs exist and have expected states
    status_state = hass.states.get("sensor.precip_status")
    assert status_state is not None
    assert status_state.state == "clear"
    assert "forecast_timeline" in status_state.attributes
    assert "providers" in status_state.attributes

    assert hass.states.get("sensor.precip_severity") is not None
    assert hass.states.get("sensor.precip_end_time") is not None
    assert hass.states.get("sensor.precip_eta") is not None
    assert hass.states.get("sensor.precip_intensity").state == "none"
    assert hass.states.get("sensor.precip_confidence") is not None
    assert hass.states.get("sensor.precip_motion") is not None
    assert hass.states.get("sensor.precip_summary") is not None
    assert hass.states.get("sensor.precip_ai_cost_today") is not None
    assert hass.states.get("binary_sensor.precip_precip_incoming").state == "off"
    assert hass.states.get("binary_sensor.precip_provider_rainviewer").state == "on"
    assert hass.states.get("binary_sensor.precip_provider_iem_nexrad").state == "off"
    assert hass.states.get("camera.precip") is not None

    # Verify diagnostics redacts secrets & exact coordinates (§9, §13)
    diag = await async_get_config_entry_diagnostics(hass, entry)
    assert diag["entry"]["data"][CONF_AI_API_KEY] == "**REDACTED**"
    assert diag["entry"]["data"][CONF_OWM_API_KEY] == "**REDACTED**"
    assert diag["entry"]["data"][CONF_LATITUDE] == "**REDACTED**"

    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_coordinator_storm_triggers_ai_and_works_with_ai_none(
    hass: HomeAssistant,
) -> None:
    """Storm inside watch radius calls AI when enabled, and also works cleanly with AI='none' (§12)."""
    ai_calls = 0

    async def _mock_ai_task(call) -> dict[str, Any]:
        nonlocal ai_calls
        ai_calls += 1
        return {
            "data": {
                "agrees_with_analysis": True,
                "precip_expected": True,
                "eta_minutes": 15,
                "duration_minutes": 45,
                "intensity": "moderate",
                "severity": 3,
                "severity_reason": "44 dBZ band nearing home",
                "hazards": ["heavy_rain"],
                "end_time_estimate": "13:00",
                "type": "rain",
                "trend": "steady",
                "confidence": 0.85,
                "headline": "Moderate rain arriving ~15 min.",
                "details": "Steady band moving NE toward home.",
            }
        }

    hass.services.async_register(
        "ai_task",
        "generate_data",
        _mock_ai_task,
        supports_response=SupportsResponse.ONLY,
    )

    wet_om = (
        ProviderVote(
            key=PROVIDER_OPENMETEO,
            name="Open-Meteo",
            weight=0.5,
            online=True,
            is_radar=False,
            precip_in_watch=True,
            present=True,
            eta_minutes=15,
            duration_minutes=45,
            peak_dbz=38.0,
        ),
        NumericEnvironment(online=True, temperature_c=16.0),
    )

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Precip",
        data={
            CONF_LATITUDE: 41.88,
            CONF_LONGITUDE: -87.63,
            CONF_PROVIDERS: [PROVIDER_RAINVIEWER, PROVIDER_OPENMETEO],
            CONF_AI_BACKEND: AI_BACKEND_HA_AI_TASK,
        },
    )
    entry.add_to_hass(hass)

    with patch(
        "custom_components.precip.providers.rainviewer.RainViewerProvider.async_get_frames",
        new=AsyncMock(return_value=_storm_frames(PROVIDER_RAINVIEWER)),
    ), patch(
        "custom_components.precip.coordinator.fetch_openmeteo_numeric",
        new=AsyncMock(return_value=wet_om),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

        assert ai_calls == 1
        assert hass.states.get("sensor.precip_summary").state == "Moderate rain arriving ~15 min."

        # Test snooze, unsnooze, and benchmark_ai services
        await hass.services.async_call(DOMAIN, "snooze", {"duration": 2}, blocking=True)
        assert hass.states.get("sensor.precip_status").attributes["snoozed_until"] is not None

        await hass.services.async_call(DOMAIN, "unsnooze", {}, blocking=True)
        assert hass.states.get("sensor.precip_status").attributes["snoozed_until"] is None

        await hass.services.async_call(DOMAIN, "benchmark_ai", {"max_events": 1}, blocking=True)
        assert ai_calls >= 2

    await hass.config_entries.async_unload(entry.entry_id)

    # Also verify AI="none" works end-to-end (§12)
    entry_none = MockConfigEntry(
        domain=DOMAIN,
        title="Precip Deterministic",
        data={
            CONF_LATITUDE: 41.88,
            CONF_LONGITUDE: -87.63,
            CONF_PROVIDERS: [PROVIDER_RAINVIEWER, PROVIDER_OPENMETEO],
            CONF_AI_BACKEND: AI_BACKEND_NONE,
        },
    )
    entry_none.add_to_hass(hass)
    with patch(
        "custom_components.precip.providers.rainviewer.RainViewerProvider.async_get_frames",
        new=AsyncMock(return_value=_storm_frames(PROVIDER_RAINVIEWER)),
    ), patch(
        "custom_components.precip.coordinator.fetch_openmeteo_numeric",
        new=AsyncMock(return_value=wet_om),
    ):
        assert await hass.config_entries.async_setup(entry_none.entry_id)
        await hass.async_block_till_done()
        assert hass.states.get("sensor.precip_severity") is not None
    await hass.config_entries.async_unload(entry_none.entry_id)
