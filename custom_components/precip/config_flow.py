"""Config flow and options flow for Precip (§11)."""

from __future__ import annotations

import asyncio
import logging
from typing import Any
from urllib.parse import urlencode

import aiohttp
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.const import UnitOfLength
from homeassistant.core import HomeAssistant, callback
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .ai.openai_compat import DEFAULT_OPENAI_BASE_URL, validate_openai_base_url
from .analysis.units import km_to_mi, mi_to_km, resolve_unit_system
from .const import (
    AI_BACKEND_ANTHROPIC,
    AI_BACKEND_GEMINI,
    AI_BACKEND_HA_AI_TASK,
    AI_BACKEND_NONE,
    AI_BACKEND_OPENAI_COMPAT,
    CONF_AI_API_KEY,
    CONF_AI_BACKEND,
    CONF_AI_BASE_URL,
    CONF_AI_MODEL,
    CONF_AI_PRICE_IN,
    CONF_AI_PRICE_OUT,
    CONF_AI_TASK_ENTITY,
    CONF_ALERT_RADIUS_KM,
    CONF_CLICK_PATH,
    CONF_LATITUDE,
    CONF_LEAD_TIME_MIN,
    CONF_LONGITUDE,
    CONF_MIN_SEVERITY,
    CONF_NAME,
    CONF_NOTIFY_MISLEADING_HIGH,
    CONF_NOTIFY_ON_END,
    CONF_NOTIFY_TARGETS,
    CONF_NWS_BYPASS,
    CONF_OWM_API_KEY,
    CONF_PROVIDERS,
    CONF_SILENT_END_UPDATES,
    CONF_SOUND_FIRST_ONLY,
    CONF_UNIT_SYSTEM,
    CONF_UPDATE_INTERVAL_MIN,
    CONF_WATCH_RADIUS_KM,
    DEFAULT_AI_PRICE_IN,
    DEFAULT_AI_PRICE_OUT,
    DEFAULT_ALERT_RADIUS_KM,
    DEFAULT_CLICK_PATH,
    DEFAULT_LEAD_TIME_MIN,
    DEFAULT_MIN_SEVERITY,
    DEFAULT_NAME,
    DEFAULT_NOTIFY_MISLEADING_HIGH,
    DEFAULT_NOTIFY_ON_END,
    DEFAULT_NWS_BYPASS,
    DEFAULT_SILENT_END_UPDATES,
    DEFAULT_SOUND_FIRST_ONLY,
    DEFAULT_UNIT_SYSTEM,
    DEFAULT_UPDATE_INTERVAL_MIN,
    DEFAULT_WATCH_RADIUS_KM,
    DOMAIN,
    PROVIDER_INFO,
    PROVIDER_OPENWEATHERMAP,
    PROVIDER_RAINVIEWER,
    UNIT_SYSTEM_AUTO,
    UNIT_SYSTEM_IMPERIAL,
    UNIT_SYSTEM_METRIC,
    USER_AGENT,
    default_providers_for_location,
)

_LOGGER = logging.getLogger(__name__)


def _discover_notify_services(hass: HomeAssistant) -> list[selector.SelectOptionDict]:
    """List every notify.mobile_app_* service first, followed by all other notify.* services."""
    services = hass.services.async_services().get("notify", {})
    mobile: list[str] = []
    other: list[str] = []
    for svc in sorted(services.keys()):
        if svc in ("send_message", "persistent_notification"):
            continue
        full = f"notify.{svc}"
        if svc.startswith("mobile_app_"):
            mobile.append(full)
        else:
            other.append(full)

    options: list[selector.SelectOptionDict] = []
    for item in mobile + other:
        label = item.removeprefix("notify.").replace("_", " ")
        options.append(selector.SelectOptionDict(value=item, label=f"{label} ({item})"))
    return options


def _provider_select_options() -> list[selector.SelectOptionDict]:
    return [
        selector.SelectOptionDict(value=key, label=meta["name"])
        for key, meta in PROVIDER_INFO.items()
    ]


def _unit_system_options() -> list[selector.SelectOptionDict]:
    return [
        selector.SelectOptionDict(
            value=UNIT_SYSTEM_AUTO,
            label="Auto (match Home Assistant unit system)",
        ),
        selector.SelectOptionDict(
            value=UNIT_SYSTEM_IMPERIAL,
            label="Miles (mi, mph)",
        ),
        selector.SelectOptionDict(
            value=UNIT_SYSTEM_METRIC,
            label="Kilometers (km, km/h)",
        ),
    ]


def _ai_backend_options() -> list[selector.SelectOptionDict]:
    return [
        selector.SelectOptionDict(
            value=AI_BACKEND_HA_AI_TASK,
            label="Home Assistant AI Task (Recommended — uses your HA AI integration)",
        ),
        selector.SelectOptionDict(
            value=AI_BACKEND_GEMINI,
            label="Google Gemini Direct (AI Studio Free / Flash-Lite)",
        ),
        selector.SelectOptionDict(
            value=AI_BACKEND_ANTHROPIC,
            label="Anthropic Claude Direct (Claude Haiku)",
        ),
        selector.SelectOptionDict(
            value=AI_BACKEND_OPENAI_COMPAT,
            label="OpenAI / OpenRouter / Groq / Ollama (OpenAI-Compatible)",
        ),
        selector.SelectOptionDict(
            value=AI_BACKEND_NONE,
            label="None (Deterministic Radar Analysis Only — $0)",
        ),
    ]


async def async_validate_providers(
    hass: HomeAssistant,
    providers: list[str],
    owm_api_key: str | None,
) -> dict[str, str]:
    """Test-fetch selected providers that need validation and return field->error_key dict."""
    errors: dict[str, str] = {}
    if not providers:
        errors[CONF_PROVIDERS] = "no_providers_selected"
        return errors

    session = async_get_clientsession(hass)
    headers = {"User-Agent": USER_AGENT}
    timeout = aiohttp.ClientTimeout(total=10.0)

    if PROVIDER_OPENWEATHERMAP in providers:
        if not owm_api_key or not owm_api_key.strip():
            errors[CONF_OWM_API_KEY] = "owm_api_key_required"
        else:
            test_url = (
                "https://tile.openweathermap.org/map/precipitation_new/5/8/11.png?"
                + urlencode({"appid": owm_api_key.strip()})
            )
            try:
                async with session.get(
                    test_url, headers=headers, timeout=timeout, allow_redirects=False
                ) as resp:
                    if resp.status in (401, 403):
                        errors[CONF_OWM_API_KEY] = "invalid_owm_api_key"
                    elif resp.status >= 400:
                        errors[CONF_OWM_API_KEY] = "owm_unreachable"
            except (TimeoutError, aiohttp.ClientError):
                errors[CONF_OWM_API_KEY] = "owm_unreachable"

    if PROVIDER_RAINVIEWER in providers and not errors:
        try:
            async with asyncio.timeout(10.0):
                async with session.get(
                    "https://api.rainviewer.com/public/weather-maps.json",
                    headers=headers,
                    allow_redirects=False,
                ) as resp:
                    if resp.status >= 500:
                        _LOGGER.debug("RainViewer returned %s during setup check", resp.status)
        except Exception as err:
            _LOGGER.debug("RainViewer non-fatal connectivity warning during setup: %s", type(err).__name__)

    return errors


async def async_validate_ai_config(
    hass: HomeAssistant,
    user_input: dict[str, Any],
) -> dict[str, str]:
    """Validate AI backend credentials and URL safety."""
    errors: dict[str, str] = {}
    backend = user_input.get(CONF_AI_BACKEND, AI_BACKEND_NONE)
    api_key = str(user_input.get(CONF_AI_API_KEY) or "").strip()
    base_url = str(user_input.get(CONF_AI_BASE_URL) or DEFAULT_OPENAI_BASE_URL).strip()

    if backend == AI_BACKEND_NONE:
        return errors

    if backend == AI_BACKEND_HA_AI_TASK:
        entity_id = user_input.get(CONF_AI_TASK_ENTITY)
        if entity_id and not str(entity_id).startswith("ai_task."):
            errors[CONF_AI_TASK_ENTITY] = "invalid_ai_task_entity"
        return errors

    if backend in (AI_BACKEND_GEMINI, AI_BACKEND_ANTHROPIC) and not api_key:
        errors[CONF_AI_API_KEY] = "ai_api_key_required"
        return errors

    if backend == AI_BACKEND_OPENAI_COMPAT:
        try:
            cleaned_base = validate_openai_base_url(base_url)
        except ValueError:
            errors[CONF_AI_BASE_URL] = "invalid_ai_base_url"
            return errors

        # Lightweight models endpoint probe if reachable
        session = async_get_clientsession(hass)
        headers = {"User-Agent": USER_AGENT}
        if api_key:
            headers["Authorization"] = f"Bearer {api_key}"
        try:
            async with session.get(
                f"{cleaned_base}/models",
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=8.0),
                allow_redirects=False,
            ) as resp:
                if resp.status in (401, 403):
                    errors[CONF_AI_API_KEY] = "invalid_ai_api_key"
        except (TimeoutError, aiohttp.ClientError):
            errors[CONF_AI_BASE_URL] = "ai_endpoint_unreachable"

    elif backend == AI_BACKEND_GEMINI:
        session = async_get_clientsession(hass)
        try:
            async with session.get(
                "https://generativelanguage.googleapis.com/v1beta/models",
                headers={"x-goog-api-key": api_key, "User-Agent": USER_AGENT},
                timeout=aiohttp.ClientTimeout(total=8.0),
                allow_redirects=False,
            ) as resp:
                if resp.status in (400, 401, 403):
                    errors[CONF_AI_API_KEY] = "invalid_ai_api_key"
        except (TimeoutError, aiohttp.ClientError):
            errors["base"] = "ai_endpoint_unreachable"

    elif backend == AI_BACKEND_ANTHROPIC:
        session = async_get_clientsession(hass)
        try:
            async with session.get(
                "https://api.anthropic.com/v1/models",
                headers={
                    "x-api-key": api_key,
                    "anthropic-version": "2023-06-01",
                    "User-Agent": USER_AGENT,
                },
                timeout=aiohttp.ClientTimeout(total=8.0),
                allow_redirects=False,
            ) as resp:
                if resp.status in (401, 403):
                    errors[CONF_AI_API_KEY] = "invalid_ai_api_key"
        except (TimeoutError, aiohttp.ClientError):
            errors["base"] = "ai_endpoint_unreachable"

    return errors


class PrecipConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Precip."""

    VERSION = 1

    def __init__(self) -> None:
        self._step1_data: dict[str, Any] = {}

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> PrecipOptionsFlow:
        """Create the Precip options flow."""
        return PrecipOptionsFlow()

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Step 1: Name, Home Location, and Radar Providers."""
        errors: dict[str, str] = {}
        default_lat = float(self.hass.config.latitude or 41.8781)
        default_lon = float(self.hass.config.longitude or -87.6298)
        default_provs = default_providers_for_location(default_lat, default_lon)

        if user_input is not None:
            providers = list(user_input.get(CONF_PROVIDERS) or [])
            owm_key = user_input.get(CONF_OWM_API_KEY)
            errors = await async_validate_providers(self.hass, providers, owm_key)
            if not errors:
                lat = float(user_input[CONF_LATITUDE])
                lon = float(user_input[CONF_LONGITUDE])
                await self.async_set_unique_id(f"precip_{lat:.2f}_{lon:.2f}")
                self._abort_if_unique_id_configured()
                self._step1_data = {
                    CONF_NAME: str(user_input.get(CONF_NAME) or DEFAULT_NAME),
                    CONF_LATITUDE: lat,
                    CONF_LONGITUDE: lon,
                    CONF_UNIT_SYSTEM: str(
                        user_input.get(CONF_UNIT_SYSTEM) or DEFAULT_UNIT_SYSTEM
                    ),
                    CONF_PROVIDERS: providers,
                    CONF_OWM_API_KEY: str(owm_key or "").strip(),
                }
                return await self.async_step_ai_notify()

        schema = vol.Schema(
            {
                vol.Required(CONF_NAME, default=DEFAULT_NAME): selector.TextSelector(),
                vol.Required(CONF_LATITUDE, default=default_lat): selector.NumberSelector(
                    selector.NumberSelectorConfig(
                        min=-85.0, max=85.0, step="any", mode=selector.NumberSelectorMode.BOX
                    )
                ),
                vol.Required(CONF_LONGITUDE, default=default_lon): selector.NumberSelector(
                    selector.NumberSelectorConfig(
                        min=-180.0, max=180.0, step="any", mode=selector.NumberSelectorMode.BOX
                    )
                ),
                vol.Optional(
                    CONF_UNIT_SYSTEM, default=DEFAULT_UNIT_SYSTEM
                ): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=_unit_system_options(),
                        mode=selector.SelectSelectorMode.DROPDOWN,
                    )
                ),
                vol.Required(CONF_PROVIDERS, default=default_provs): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=_provider_select_options(),
                        multiple=True,
                        mode=selector.SelectSelectorMode.LIST,
                    )
                ),
                vol.Optional(CONF_OWM_API_KEY, default=""): selector.TextSelector(
                    selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
                ),
            }
        )

        return self.async_show_form(
            step_id="user",
            data_schema=schema,
            errors=errors,
        )

    async def async_step_ai_notify(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Step 2: AI Vision Backend & Mobile Notification Targets."""
        errors: dict[str, str] = {}
        has_ai_task = bool(self.hass.states.async_all("ai_task"))
        default_ai = AI_BACKEND_HA_AI_TASK if has_ai_task else AI_BACKEND_NONE
        notify_opts = _discover_notify_services(self.hass)

        if user_input is not None:
            errors = await async_validate_ai_config(self.hass, user_input)
            if not errors:
                full_data = {
                    **self._step1_data,
                    CONF_AI_BACKEND: user_input.get(CONF_AI_BACKEND, AI_BACKEND_NONE),
                    CONF_AI_TASK_ENTITY: user_input.get(CONF_AI_TASK_ENTITY),
                    CONF_AI_MODEL: str(user_input.get(CONF_AI_MODEL) or "").strip(),
                    CONF_AI_API_KEY: str(user_input.get(CONF_AI_API_KEY) or "").strip(),
                    CONF_AI_BASE_URL: str(
                        user_input.get(CONF_AI_BASE_URL) or DEFAULT_OPENAI_BASE_URL
                    ).strip(),
                    CONF_NOTIFY_TARGETS: list(user_input.get(CONF_NOTIFY_TARGETS) or []),
                }
                return self.async_create_entry(
                    title=self._step1_data.get(CONF_NAME, DEFAULT_NAME),
                    data=full_data,
                )

        fields: dict[Any, Any] = {
            vol.Required(CONF_AI_BACKEND, default=default_ai): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=_ai_backend_options(),
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            ),
            vol.Optional(CONF_AI_TASK_ENTITY): selector.EntitySelector(
                selector.EntitySelectorConfig(domain="ai_task")
            ),
            vol.Optional(CONF_AI_MODEL, default=""): selector.TextSelector(),
            vol.Optional(CONF_AI_API_KEY, default=""): selector.TextSelector(
                selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
            ),
            vol.Optional(
                CONF_AI_BASE_URL, default=DEFAULT_OPENAI_BASE_URL
            ): selector.TextSelector(),
            vol.Optional(CONF_NOTIFY_TARGETS, default=[]): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=notify_opts,
                    multiple=True,
                    custom_value=True,
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            ),
        }

        return self.async_show_form(
            step_id="ai_notify",
            data_schema=vol.Schema(fields),
            errors=errors,
        )


class PrecipOptionsFlow(config_entries.OptionsFlow):
    """Handle Precip runtime options (§11)."""

    def __init__(self) -> None:
        self._form_unit_system: str = UNIT_SYSTEM_METRIC

    async def async_step_init(
        self, user_input: dict[str, Any] | None = None
    ) -> FlowResult:
        """Manage Precip radii, units, notification preferences, providers, and AI settings."""
        errors: dict[str, str] = {}
        cfg = {**self.config_entry.data, **self.config_entry.options}
        notify_opts = _discover_notify_services(self.hass)

        units_cfg = getattr(self.hass.config, "units", None)
        hass_is_imperial = bool(
            units_cfg is not None
            and getattr(units_cfg, "length_unit", None) == UnitOfLength.MILES
        )
        configured_unit = str(cfg.get(CONF_UNIT_SYSTEM, DEFAULT_UNIT_SYSTEM))
        resolved_unit = resolve_unit_system(configured_unit, hass_is_imperial)

        # Ensure already-configured custom targets remain selectable
        existing_targets: list[str] = list(cfg.get(CONF_NOTIFY_TARGETS) or [])
        known_vals = {opt["value"] for opt in notify_opts}
        for tgt in existing_targets:
            if tgt not in known_vals:
                notify_opts.append(selector.SelectOptionDict(value=tgt, label=tgt))

        if user_input is not None:
            providers = list(user_input.get(CONF_PROVIDERS) or [])
            owm_key = user_input.get(CONF_OWM_API_KEY)
            errors.update(await async_validate_providers(self.hass, providers, owm_key))
            errors.update(await async_validate_ai_config(self.hass, user_input))
            if not errors:
                saved = dict(user_input)
                if self._form_unit_system == UNIT_SYSTEM_IMPERIAL:
                    if CONF_WATCH_RADIUS_KM in saved:
                        saved[CONF_WATCH_RADIUS_KM] = max(
                            25, min(200, round(mi_to_km(float(saved[CONF_WATCH_RADIUS_KM]))))
                        )
                    if CONF_ALERT_RADIUS_KM in saved:
                        saved[CONF_ALERT_RADIUS_KM] = max(
                            5, min(80, round(mi_to_km(float(saved[CONF_ALERT_RADIUS_KM]))))
                        )
                return self.async_create_entry(title="", data=saved)

        self._form_unit_system = resolved_unit
        is_imperial = resolved_unit == UNIT_SYSTEM_IMPERIAL
        watch_km_val = float(cfg.get(CONF_WATCH_RADIUS_KM, DEFAULT_WATCH_RADIUS_KM))
        alert_km_val = float(cfg.get(CONF_ALERT_RADIUS_KM, DEFAULT_ALERT_RADIUS_KM))
        watch_default = (
            max(15, min(125, round(km_to_mi(watch_km_val))))
            if is_imperial
            else int(round(watch_km_val))
        )
        alert_default = (
            max(3, min(50, round(km_to_mi(alert_km_val))))
            if is_imperial
            else int(round(alert_km_val))
        )

        lat_default = float(cfg.get(CONF_LATITUDE, self.hass.config.latitude or 41.8781))
        lon_default = float(cfg.get(CONF_LONGITUDE, self.hass.config.longitude or -87.6298))
        provs_default = list(
            cfg.get(CONF_PROVIDERS) or default_providers_for_location(lat_default, lon_default)
        )

        schema_dict: dict[Any, Any] = {
            vol.Optional(
                CONF_UNIT_SYSTEM, default=configured_unit
            ): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=_unit_system_options(),
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            ),
            vol.Optional(
                CONF_NOTIFY_TARGETS, default=existing_targets
            ): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=notify_opts,
                    multiple=True,
                    custom_value=True,
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            ),
            vol.Required(
                CONF_WATCH_RADIUS_KM,
                default=watch_default,
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=15 if is_imperial else 25,
                    max=125 if is_imperial else 200,
                    step=5,
                    unit_of_measurement="mi" if is_imperial else "km",
                )
            ),
            vol.Required(
                CONF_ALERT_RADIUS_KM,
                default=alert_default,
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=3 if is_imperial else 5,
                    max=50 if is_imperial else 80,
                    step=1 if is_imperial else 5,
                    unit_of_measurement="mi" if is_imperial else "km",
                )
            ),
            vol.Required(
                CONF_LEAD_TIME_MIN,
                default=int(cfg.get(CONF_LEAD_TIME_MIN, DEFAULT_LEAD_TIME_MIN)),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=15, max=120, step=5, unit_of_measurement="min"
                )
            ),
            vol.Required(
                CONF_MIN_SEVERITY,
                default=int(cfg.get(CONF_MIN_SEVERITY, DEFAULT_MIN_SEVERITY)),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(min=0, max=5, step=1)
            ),
            vol.Required(
                CONF_SOUND_FIRST_ONLY,
                default=bool(cfg.get(CONF_SOUND_FIRST_ONLY, DEFAULT_SOUND_FIRST_ONLY)),
            ): selector.BooleanSelector(),
            vol.Required(
                CONF_SILENT_END_UPDATES,
                default=bool(cfg.get(CONF_SILENT_END_UPDATES, DEFAULT_SILENT_END_UPDATES)),
            ): selector.BooleanSelector(),
            vol.Required(
                CONF_NOTIFY_ON_END,
                default=bool(cfg.get(CONF_NOTIFY_ON_END, DEFAULT_NOTIFY_ON_END)),
            ): selector.BooleanSelector(),
            vol.Required(
                CONF_NOTIFY_MISLEADING_HIGH,
                default=bool(
                    cfg.get(CONF_NOTIFY_MISLEADING_HIGH, DEFAULT_NOTIFY_MISLEADING_HIGH)
                ),
            ): selector.BooleanSelector(),
            vol.Required(
                CONF_NWS_BYPASS,
                default=bool(cfg.get(CONF_NWS_BYPASS, DEFAULT_NWS_BYPASS)),
            ): selector.BooleanSelector(),
            vol.Required(
                CONF_CLICK_PATH,
                default=str(cfg.get(CONF_CLICK_PATH, DEFAULT_CLICK_PATH)),
            ): selector.TextSelector(),
            vol.Required(
                CONF_UPDATE_INTERVAL_MIN,
                default=int(cfg.get(CONF_UPDATE_INTERVAL_MIN, DEFAULT_UPDATE_INTERVAL_MIN)),
            ): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=10, max=30, step=5, unit_of_measurement="min"
                )
            ),
            vol.Required(CONF_LATITUDE, default=lat_default): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=-85.0, max=85.0, step="any", mode=selector.NumberSelectorMode.BOX
                )
            ),
            vol.Required(CONF_LONGITUDE, default=lon_default): selector.NumberSelector(
                selector.NumberSelectorConfig(
                    min=-180.0, max=180.0, step="any", mode=selector.NumberSelectorMode.BOX
                )
            ),
            vol.Required(CONF_PROVIDERS, default=provs_default): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=_provider_select_options(),
                    multiple=True,
                    mode=selector.SelectSelectorMode.LIST,
                )
            ),
            vol.Optional(
                CONF_OWM_API_KEY, default=str(cfg.get(CONF_OWM_API_KEY) or "")
            ): selector.TextSelector(
                selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
            ),
            vol.Required(
                CONF_AI_BACKEND, default=str(cfg.get(CONF_AI_BACKEND, AI_BACKEND_NONE))
            ): selector.SelectSelector(
                selector.SelectSelectorConfig(
                    options=_ai_backend_options(),
                    mode=selector.SelectSelectorMode.DROPDOWN,
                )
            ),
        }

        if cfg.get(CONF_AI_TASK_ENTITY):
            schema_dict[
                vol.Optional(CONF_AI_TASK_ENTITY, default=cfg[CONF_AI_TASK_ENTITY])
            ] = selector.EntitySelector(selector.EntitySelectorConfig(domain="ai_task"))
        else:
            schema_dict[vol.Optional(CONF_AI_TASK_ENTITY)] = selector.EntitySelector(
                selector.EntitySelectorConfig(domain="ai_task")
            )

        schema_dict.update(
            {
                vol.Optional(
                    CONF_AI_MODEL, default=str(cfg.get(CONF_AI_MODEL) or "")
                ): selector.TextSelector(),
                vol.Optional(
                    CONF_AI_API_KEY, default=str(cfg.get(CONF_AI_API_KEY) or "")
                ): selector.TextSelector(
                    selector.TextSelectorConfig(type=selector.TextSelectorType.PASSWORD)
                ),
                vol.Optional(
                    CONF_AI_BASE_URL,
                    default=str(cfg.get(CONF_AI_BASE_URL) or DEFAULT_OPENAI_BASE_URL),
                ): selector.TextSelector(),
                vol.Required(
                    CONF_AI_PRICE_IN,
                    default=float(cfg.get(CONF_AI_PRICE_IN, DEFAULT_AI_PRICE_IN)),
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(
                        min=0.0, max=100.0, step=0.01, mode=selector.NumberSelectorMode.BOX
                    )
                ),
                vol.Required(
                    CONF_AI_PRICE_OUT,
                    default=float(cfg.get(CONF_AI_PRICE_OUT, DEFAULT_AI_PRICE_OUT)),
                ): selector.NumberSelector(
                    selector.NumberSelectorConfig(
                        min=0.0, max=200.0, step=0.01, mode=selector.NumberSelectorMode.BOX
                    )
                ),
            }
        )

        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(schema_dict),
            errors=errors,
        )
