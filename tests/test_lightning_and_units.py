"""Tests for lightning strike tracking, lightning probability, and km/miles unit switching."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, patch

import numpy as np
from homeassistant.const import UnitOfLength
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType
from pytest_homeassistant_custom_component.common import MockConfigEntry

from custom_components.precip.analysis.composite import (
    build_ai_composite_png,
    build_camera_gif,
)
from custom_components.precip.analysis.consensus import ProviderVote
from custom_components.precip.analysis.lightning import (
    LightningCell,
    LightningObservation,
    assess_lightning,
)
from custom_components.precip.analysis.motion import format_motion_text
from custom_components.precip.analysis.severity import (
    AlertSummary,
    NumericEnvironment,
    estimate_severity,
)
from custom_components.precip.analysis.units import (
    format_distance,
    format_speed,
    km_to_mi,
    mi_to_km,
    resolve_unit_system,
)
from custom_components.precip.const import (
    AI_BACKEND_NONE,
    CONF_AI_BACKEND,
    CONF_AI_BASE_URL,
    CONF_ALERT_RADIUS_KM,
    CONF_LATITUDE,
    CONF_LEAD_TIME_MIN,
    CONF_LONGITUDE,
    CONF_MIN_SEVERITY,
    CONF_NOTIFY_ON_END,
    CONF_NWS_BYPASS,
    CONF_OWM_API_KEY,
    CONF_PROVIDERS,
    CONF_SILENT_END_UPDATES,
    CONF_SOUND_FIRST_ONLY,
    CONF_UNIT_SYSTEM,
    CONF_UPDATE_INTERVAL_MIN,
    CONF_WATCH_RADIUS_KM,
    DOMAIN,
    PROVIDER_NOAA_LIGHTNING,
    PROVIDER_OPENMETEO,
    PROVIDER_RAINVIEWER,
    UNIT_SYSTEM_AUTO,
    UNIT_SYSTEM_IMPERIAL,
    UNIT_SYSTEM_METRIC,
)
from custom_components.precip.providers.base import RadarFrame
from custom_components.precip.providers.noaa_lightning import (
    extract_lightning_cells_from_rgba,
)


def test_unit_resolution_and_formatting() -> None:
    """Verify unit system resolution, conversion, and motion/distance formatting."""
    assert resolve_unit_system(UNIT_SYSTEM_AUTO, hass_is_imperial=True) == UNIT_SYSTEM_IMPERIAL
    assert resolve_unit_system(UNIT_SYSTEM_AUTO, hass_is_imperial=False) == UNIT_SYSTEM_METRIC
    assert resolve_unit_system(UNIT_SYSTEM_IMPERIAL, hass_is_imperial=False) == UNIT_SYSTEM_IMPERIAL
    assert resolve_unit_system(UNIT_SYSTEM_METRIC, hass_is_imperial=True) == UNIT_SYSTEM_METRIC

    assert round(km_to_mi(80.0), 1) == 49.7
    assert round(mi_to_km(50.0), 1) == 80.5

    assert format_distance(16.09344, UNIT_SYSTEM_IMPERIAL, decimals=1) == "10.0 mi"
    assert format_distance(16.0, UNIT_SYSTEM_METRIC, decimals=1) == "16.0 km"
    assert format_distance(None, UNIT_SYSTEM_IMPERIAL) == "—"

    assert format_speed(40.0, UNIT_SYSTEM_METRIC) == "40 km/h"
    assert format_speed(40.0, UNIT_SYSTEM_IMPERIAL) == "25 mph"

    assert format_motion_text(45.0, 40.0, UNIT_SYSTEM_METRIC) == "NE 40 km/h"
    assert format_motion_text(45.0, 40.0, UNIT_SYSTEM_IMPERIAL) == "NE 25 mph"
    assert format_motion_text(None, 0.0, UNIT_SYSTEM_IMPERIAL) == "Stationary"


def test_extract_lightning_cells_from_rgba() -> None:
    """Verify spatial bucketing, alert/watch counting, and bearing/distance from WMS RGBA."""
    rgba = np.zeros((256, 256, 4), dtype=np.uint8)
    # Center is (127.5, 127.5), watch_radius=80 km => 160/256 = 0.625 km/px
    # Place 1 intense strike ~10 km directly North (dy = -16 px => y=111, x=128)
    rgba[111, 128] = [255, 69, 0, 255]
    # Place 1 moderate strike ~50 km directly East (dx = +80 px => y=128, x=208)
    rgba[128, 208] = [255, 255, 0, 255]
    # Place 1 strike in corner outside watch circle (dist > 80 km) -> must be ignored
    rgba[2, 2] = [255, 69, 0, 255]

    cells, in_watch, in_alert = extract_lightning_cells_from_rgba(
        rgba, watch_radius_km=80.0, alert_radius_km=25.0
    )
    assert in_watch == 2
    assert in_alert == 1
    assert len(cells) == 2
    assert cells[0].distance_km < 12.0
    assert cells[0].bearing_cardinal == "N"
    assert cells[0].intensity >= 0.8
    assert 45.0 <= cells[1].distance_km <= 55.0
    assert cells[1].bearing_cardinal == "E"


def test_lightning_probability_scenarios() -> None:
    """Verify lightning probability across clear, convective, active strikes, snow, and NWS alerts."""
    # 1. Clear & stable -> 0%
    clear = assess_lightning(
        observation=LightningObservation(online=True),
        env=NumericEnvironment(online=True, temperature_c=20.0, cape_j_kg=50.0),
        peak_dbz=0.0,
        present=False,
        precip_in_watch=False,
    )
    assert clear.probability == 0
    assert clear.risk_level == "none"

    # 2. Active strikes inside alert radius -> extreme (>=85%)
    active_alert = assess_lightning(
        observation=LightningObservation(
            online=True,
            strikes_in_watch=6,
            strikes_in_alert=3,
            closest_km=7.5,
            closest_bearing_deg=225.0,
            closest_bearing_cardinal="SW",
            trend="increasing",
        ),
        env=NumericEnvironment(online=True, temperature_c=24.0, cape_j_kg=1800.0),
        peak_dbz=50.0,
        present=True,
        precip_in_watch=True,
    )
    assert active_alert.probability >= 90
    assert active_alert.risk_level == "extreme"
    assert active_alert.strikes_in_alert == 3

    # 3. No observed strikes yet, but strong CAPE + negative LI + 50 dBZ convective core
    convective = assess_lightning(
        observation=LightningObservation(online=True, strikes_in_watch=0, strikes_in_alert=0),
        env=NumericEnvironment(
            online=True,
            temperature_c=26.0,
            cape_j_kg=2200.0,
            lifted_index=-5.0,
            convective_inhibition=10.0,
        ),
        peak_dbz=50.0,
        present=True,
        precip_in_watch=True,
    )
    assert convective.probability >= 55
    assert convective.risk_level in ("high", "extreme")

    # 4. Cold winter snow with no detected strikes suppresses false lightning probability
    cold_snow = assess_lightning(
        observation=LightningObservation(online=True, strikes_in_watch=0, strikes_in_alert=0),
        env=NumericEnvironment(
            online=True,
            temperature_c=-4.0,
            cape_j_kg=400.0,
            precip_type="snow",
            snowfall_next_hour_cm=2.0,
        ),
        peak_dbz=44.0,
        present=True,
        precip_in_watch=True,
    )
    assert cold_snow.probability == 0

    # 5. Severe Thunderstorm Warning sets high probability floor
    nws_svr = assess_lightning(
        observation=LightningObservation(online=False),
        nws_alerts=[
            AlertSummary(
                alert_id="svr-1",
                event="Severe Thunderstorm Warning",
                severity="Severe",
                is_warning=True,
            )
        ],
    )
    assert nws_svr.probability >= 90
    assert nws_svr.risk_level == "extreme"


def test_severity_and_composite_imperial_with_lightning() -> None:
    """Verify severity reasons and radar GIF/PNG render cleanly in imperial mode with lightning."""
    sev = estimate_severity(
        peak_dbz=46.0,
        mean_dbz=38.0,
        echo_coverage_fraction=0.15,
        speed_kmh=60.0,
        present=True,
        unit_system=UNIT_SYSTEM_IMPERIAL,
        lightning_in_alert=2,
        lightning_closest_km=12.0,
        lightning_probability=90,
    )
    assert "lightning" in sev.hazards
    assert sev.severity >= 3
    assert any("mph" in r for r in sev.severity_reasons)
    assert any("mi away" in r for r in sev.severity_reasons)

    now = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)
    grid = np.zeros((256, 256), dtype=np.float32)
    grid[100:140, 100:140] = 45.0
    frames = [(now - timedelta(minutes=10), grid), (now, grid)]
    pts = [(0.42, 0.58, 0.9), (0.35, 0.62, 0.5)]

    gif = build_camera_gif(
        real_frames=frames,
        extrapolated_grids=[(15, grid)],
        provider_name="Test",
        watch_radius_km=80.0,
        alert_radius_km=25.0,
        bearing_deg=45.0,
        speed_kmh=40.0,
        unit_system=UNIT_SYSTEM_IMPERIAL,
        lightning_points=pts,
    )
    assert gif[:6] in (b"GIF87a", b"GIF89a")

    png = build_ai_composite_png(
        frames=frames,
        provider_name="Test",
        watch_radius_km=80.0,
        alert_radius_km=25.0,
        bearing_deg=45.0,
        speed_kmh=40.0,
        unit_system=UNIT_SYSTEM_IMPERIAL,
        lightning_points=pts,
    )
    assert png[:8] == b"\x89PNG\r\n\x1a\n"


async def test_coordinator_imperial_and_lightning_entities(hass: HomeAssistant) -> None:
    """Verify lightning sensors, binary sensor, and imperial unit formatting end-to-end."""
    now = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)
    yy, xx = np.ogrid[:256, :256]
    storm_frames = [
        RadarFrame(
            timestamp=now - timedelta(minutes=(3 - i) * 5),
            intensity_grid=np.where(
                np.sqrt((xx - (100.0 + i * 6.0)) ** 2 + (yy - (156.0 - i * 6.0)) ** 2) < 24.0,
                48.0,
                0.0,
            ).astype(np.float32),
            source_key=PROVIDER_RAINVIEWER,
            raw_png_bytes=b"",
        )
        for i in range(4)
    ]

    om_result = (
        ProviderVote(
            key=PROVIDER_OPENMETEO,
            name="Open-Meteo",
            weight=0.5,
            online=True,
            is_radar=False,
            precip_in_watch=True,
            present=True,
            eta_minutes=20,
            duration_minutes=45,
            peak_dbz=42.0,
        ),
        NumericEnvironment(
            online=True,
            temperature_c=23.0,
            cape_j_kg=1600.0,
            lifted_index=-4.0,
            weather_code=95,
        ),
    )

    lt_obs = LightningObservation(
        online=True,
        strikes_in_watch=5,
        strikes_in_alert=2,
        closest_km=16.1,
        closest_bearing_deg=225.0,
        closest_bearing_cardinal="SW",
        trend="increasing",
        last_strike_utc=now,
        frame_utc=now,
        cells=[
            LightningCell(
                x_frac=0.42,
                y_frac=0.58,
                distance_km=16.1,
                bearing_deg=225.0,
                bearing_cardinal="SW",
                intensity=0.85,
            )
        ],
    )

    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Precip",
        data={
            CONF_LATITUDE: 41.88,
            CONF_LONGITUDE: -87.63,
            CONF_UNIT_SYSTEM: UNIT_SYSTEM_IMPERIAL,
            CONF_PROVIDERS: [
                PROVIDER_RAINVIEWER,
                PROVIDER_OPENMETEO,
                PROVIDER_NOAA_LIGHTNING,
            ],
            CONF_AI_BACKEND: AI_BACKEND_NONE,
        },
    )
    entry.add_to_hass(hass)

    with patch(
        "custom_components.precip.providers.rainviewer.RainViewerProvider.async_get_frames",
        new=AsyncMock(return_value=storm_frames),
    ), patch(
        "custom_components.precip.coordinator.fetch_openmeteo_numeric",
        new=AsyncMock(return_value=om_result),
    ), patch(
        "custom_components.precip.providers.noaa_lightning.NoaaLightningProvider.async_get_observation",
        new=AsyncMock(return_value=lt_obs),
    ):
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    status = hass.states.get("sensor.precip_status")
    assert status is not None
    assert status.attributes["unit_system"] == UNIT_SYSTEM_IMPERIAL
    assert "mph" in status.attributes["motion"]
    assert status.attributes["lightning"]["probability"] >= 85
    assert status.attributes["lightning"]["strikes_in_watch"] == 5
    assert status.attributes["lightning"]["strikes_in_alert"] == 2
    assert status.attributes["lightning"]["closest_mi"] == 10.0

    prob_sensor = hass.states.get("sensor.precip_lightning_probability")
    assert prob_sensor is not None
    assert int(prob_sensor.state) >= 85

    strikes_sensor = hass.states.get("sensor.precip_lightning_strikes")
    assert strikes_sensor is not None
    assert int(strikes_sensor.state) == 5

    dist_sensor = hass.states.get("sensor.precip_closest_lightning")
    assert dist_sensor is not None
    assert float(dist_sensor.state) == 10.0
    assert dist_sensor.attributes.get("unit_of_measurement") == UnitOfLength.MILES

    nearby_bin = hass.states.get("binary_sensor.precip_lightning_nearby")
    assert nearby_bin is not None
    assert nearby_bin.state == "on"

    assert await hass.config_entries.async_unload(entry.entry_id)


async def test_options_flow_imperial_radius_conversion(hass: HomeAssistant) -> None:
    """Verify options flow displays miles when configured imperial and saves km internally."""
    entry = MockConfigEntry(
        domain=DOMAIN,
        title="Precip",
        data={
            CONF_LATITUDE: 41.88,
            CONF_LONGITUDE: -87.63,
            CONF_UNIT_SYSTEM: UNIT_SYSTEM_IMPERIAL,
            CONF_PROVIDERS: [PROVIDER_RAINVIEWER, PROVIDER_OPENMETEO],
            CONF_AI_BACKEND: AI_BACKEND_NONE,
        },
    )
    entry.add_to_hass(hass)

    with patch(
        "custom_components.precip.config_flow.async_validate_providers",
        return_value={},
    ):
        opt_init = await hass.config_entries.options.async_init(entry.entry_id)
        assert opt_init["type"] is FlowResultType.FORM

        # User enters 50 mi watch radius and 15 mi alert radius
        opt_done = await hass.config_entries.options.async_configure(
            opt_init["flow_id"],
            {
                CONF_UNIT_SYSTEM: UNIT_SYSTEM_IMPERIAL,
                CONF_WATCH_RADIUS_KM: 50,
                CONF_ALERT_RADIUS_KM: 15,
                CONF_LEAD_TIME_MIN: 60,
                CONF_MIN_SEVERITY: 1,
                CONF_SOUND_FIRST_ONLY: False,
                CONF_SILENT_END_UPDATES: True,
                CONF_NOTIFY_ON_END: False,
                CONF_NWS_BYPASS: True,
                "click_path": "/precip",
                CONF_UPDATE_INTERVAL_MIN: 15,
                CONF_LATITUDE: 41.88,
                CONF_LONGITUDE: -87.63,
                CONF_PROVIDERS: [PROVIDER_RAINVIEWER, PROVIDER_OPENMETEO],
                CONF_OWM_API_KEY: "",
                CONF_AI_BACKEND: AI_BACKEND_NONE,
                "ai_model": "",
                "ai_api_key": "",
                CONF_AI_BASE_URL: "https://api.openai.com/v1",
                "ai_price_in_per_m": 0.25,
                "ai_price_out_per_m": 1.50,
            },
        )
        assert opt_done["type"] is FlowResultType.CREATE_ENTRY
        # 50 mi ≈ 80 km, 15 mi ≈ 24 km
        assert entry.options[CONF_WATCH_RADIUS_KM] == 80
        assert entry.options[CONF_ALERT_RADIUS_KM] == 24
        assert entry.options[CONF_UNIT_SYSTEM] == UNIT_SYSTEM_IMPERIAL
