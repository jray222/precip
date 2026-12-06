"""Tests for Precip config flow, options flow, and URL/key validation."""

from __future__ import annotations

from unittest.mock import patch

import pytest
from homeassistant import config_entries
from homeassistant.core import HomeAssistant
from homeassistant.data_entry_flow import FlowResultType

from custom_components.precip.ai.base import parse_ai_verdict
from custom_components.precip.ai.openai_compat import validate_openai_base_url
from custom_components.precip.const import (
    AI_BACKEND_NONE,
    AI_BACKEND_OPENAI_COMPAT,
    CONF_AI_BACKEND,
    CONF_AI_BASE_URL,
    CONF_ALERT_RADIUS_KM,
    CONF_LATITUDE,
    CONF_LEAD_TIME_MIN,
    CONF_LONGITUDE,
    CONF_MIN_SEVERITY,
    CONF_NAME,
    CONF_NOTIFY_ON_END,
    CONF_NWS_BYPASS,
    CONF_OWM_API_KEY,
    CONF_PROVIDERS,
    CONF_SILENT_END_UPDATES,
    CONF_SOUND_FIRST_ONLY,
    CONF_UPDATE_INTERVAL_MIN,
    CONF_WATCH_RADIUS_KM,
    DOMAIN,
    PROVIDER_IEM_NEXRAD,
    PROVIDER_NOAA_MRMS,
    PROVIDER_NWS_ALERTS,
    PROVIDER_OPENMETEO,
    PROVIDER_OPENWEATHERMAP,
    PROVIDER_RAINVIEWER,
)
from custom_components.precip.providers.nws_alerts import sanitize_weather_gov_url


def test_openai_base_url_ssrf_validation() -> None:
    """Ensure arbitrary schemes and cloud metadata SSRF targets are rejected (§13)."""
    assert (
        validate_openai_base_url("http://localhost:11434/v1/")
        == "http://localhost:11434/v1"
    )
    assert (
        validate_openai_base_url("https://openrouter.ai/api/v1")
        == "https://openrouter.ai/api/v1"
    )
    with pytest.raises(ValueError):
        validate_openai_base_url("file:///etc/passwd")
    with pytest.raises(ValueError):
        validate_openai_base_url("http://169.254.169.254/latest/meta-data")
    with pytest.raises(ValueError):
        validate_openai_base_url("http://[::ffff:169.254.169.254]/v1")
    with pytest.raises(ValueError):
        validate_openai_base_url("http://[fd00:ec2::254]/v1")
    with pytest.raises(ValueError):
        validate_openai_base_url("http://metadata.google.internal./computeMetadata/v1")
    with pytest.raises(ValueError):
        validate_openai_base_url("https://user:secret@api.openai.com/v1")
    with pytest.raises(ValueError):
        validate_openai_base_url("http://2852039166/v1")

    # NWS URL parser differential protection
    assert sanitize_weather_gov_url("https://alerts.weather.gov/cap/us.php?x=1") is not None
    assert sanitize_weather_gov_url("https://evil.com\\@alerts.weather.gov") is None
    assert sanitize_weather_gov_url("https://user@alerts.weather.gov/test") is None
    assert sanitize_weather_gov_url("http://alerts.weather.gov/test") is None

    # AI parser resilience against string booleans, NaN, Inf, and non-list hazards
    v = parse_ai_verdict(
        {
            "agrees_with_analysis": "false",
            "precip_expected": "false",
            "eta_minutes": "inf",
            "severity": "nan",
            "hazards": 12345,
            "confidence": "nan",
            "headline": "Clear",
            "details": "None",
        },
        model="test",
    )
    assert v.agrees_with_analysis is False
    assert v.precip_expected is False
    assert v.eta_minutes is None
    assert v.severity == 0
    assert v.hazards == []
    assert v.confidence == 0.7


async def test_config_flow_us_defaults_and_full_setup(hass: HomeAssistant) -> None:
    """Test two-step user setup flow with Midwest US coordinates."""
    hass.config.latitude = 41.8781
    hass.config.longitude = -87.6298

    result = await hass.config_entries.flow.async_init(
        DOMAIN, context={"source": config_entries.SOURCE_USER}
    )
    assert result["type"] is FlowResultType.FORM
    assert result["step_id"] == "user"

    # Selecting OpenWeatherMap without API key surfaces clear per-provider error
    bad_step1 = await hass.config_entries.flow.async_configure(
        result["flow_id"],
        {
            CONF_NAME: "Precip",
            CONF_LATITUDE: 41.8781,
            CONF_LONGITUDE: -87.6298,
            CONF_PROVIDERS: [PROVIDER_RAINVIEWER, PROVIDER_OPENWEATHERMAP],
            CONF_OWM_API_KEY: "",
        },
    )
    assert bad_step1["type"] is FlowResultType.FORM
    assert bad_step1["errors"] == {CONF_OWM_API_KEY: "owm_api_key_required"}

    # Valid US provider selection advances to step 2 (ai_notify)
    with patch(
        "custom_components.precip.config_flow.async_validate_providers",
        return_value={},
    ), patch(
        "custom_components.precip.async_setup_entry",
        return_value=True,
    ):
        step2 = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {
                CONF_NAME: "Precip",
                CONF_LATITUDE: 41.8781,
                CONF_LONGITUDE: -87.6298,
                CONF_PROVIDERS: [
                    PROVIDER_RAINVIEWER,
                    PROVIDER_IEM_NEXRAD,
                    PROVIDER_NOAA_MRMS,
                    PROVIDER_OPENMETEO,
                    PROVIDER_NWS_ALERTS,
                ],
                CONF_OWM_API_KEY: "",
            },
        )
        assert step2["type"] is FlowResultType.FORM
        assert step2["step_id"] == "ai_notify"

        # Invalid SSRF base URL rejected in step 2
        bad_ai = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {
                CONF_AI_BACKEND: AI_BACKEND_OPENAI_COMPAT,
                CONF_AI_BASE_URL: "http://169.254.169.254/v1",
            },
        )
        assert bad_ai["type"] is FlowResultType.FORM
        assert bad_ai["errors"] == {CONF_AI_BASE_URL: "invalid_ai_base_url"}

        # Complete setup with AI set to "none"
        created = await hass.config_entries.flow.async_configure(
            result["flow_id"],
            {
                CONF_AI_BACKEND: AI_BACKEND_NONE,
            },
        )
        await hass.async_block_till_done()

    assert created["type"] is FlowResultType.CREATE_ENTRY
    assert created["title"] == "Precip"
    entry = created["result"]
    assert PROVIDER_IEM_NEXRAD in entry.data[CONF_PROVIDERS]

    # Exercise options flow
    with patch(
        "custom_components.precip.config_flow.async_validate_providers",
        return_value={},
    ):
        opt_init = await hass.config_entries.options.async_init(entry.entry_id)
        assert opt_init["type"] is FlowResultType.FORM

        opt_done = await hass.config_entries.options.async_configure(
            opt_init["flow_id"],
            {
                CONF_WATCH_RADIUS_KM: 100,
                CONF_ALERT_RADIUS_KM: 30,
                CONF_LEAD_TIME_MIN: 45,
                CONF_MIN_SEVERITY: 2,
                CONF_SOUND_FIRST_ONLY: False,
                CONF_SILENT_END_UPDATES: True,
                CONF_NOTIFY_ON_END: False,
                CONF_NWS_BYPASS: True,
                "click_path": "/precip",
                CONF_UPDATE_INTERVAL_MIN: 15,
                CONF_LATITUDE: 41.8781,
                CONF_LONGITUDE: -87.6298,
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
        assert entry.options[CONF_WATCH_RADIUS_KM] == 100
