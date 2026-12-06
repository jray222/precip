"""Frontend card auto-registration and /precip sidebar panel registration (§9b)."""

from __future__ import annotations

import logging
from pathlib import Path

from homeassistant.components import panel_custom
from homeassistant.components.frontend import add_extra_js_url, async_remove_panel
from homeassistant.components.http import StaticPathConfig
from homeassistant.core import HomeAssistant

from ..const import (
    CARD_FILENAME,
    DOMAIN,
    NAME,
    PANEL_COMPONENT_NAME,
    PANEL_URL_PATH,
    STATIC_URL_BASE,
    VERSION,
)

_LOGGER = logging.getLogger(__name__)

FRONTEND_DIR = Path(__file__).parent
CARD_URL_WITH_VERSION = f"{STATIC_URL_BASE}/{CARD_FILENAME}?v={VERSION}"


async def async_setup_frontend(hass: HomeAssistant) -> None:
    """Serve precip-card.js, auto-load extra JS module, and register /precip sidebar panel."""
    state_key = f"{DOMAIN}_frontend_registered"
    if hass.data.get(state_key):
        return

    if getattr(hass, "http", None) is not None:
        try:
            await hass.http.async_register_static_paths(
                [
                    StaticPathConfig(
                        url_path=STATIC_URL_BASE,
                        path=str(FRONTEND_DIR),
                        cache_headers=True,
                    )
                ]
            )
        except Exception as err:
            _LOGGER.debug("Static path %s registration note: %s", STATIC_URL_BASE, err)

        try:
            add_extra_js_url(hass, CARD_URL_WITH_VERSION)
        except Exception as err:
            _LOGGER.debug("Could not register extra JS URL: %s", err)

        try:
            await panel_custom.async_register_panel(
                hass,
                frontend_url_path=PANEL_URL_PATH,
                webcomponent_name=PANEL_COMPONENT_NAME,
                sidebar_title=NAME,
                sidebar_icon="mdi:weather-pouring",
                module_url=CARD_URL_WITH_VERSION,
                embed_iframe=False,
                require_admin=False,
            )
        except ValueError:
            # Panel already registered
            pass
        except Exception as err:
            _LOGGER.debug("Panel registration skipped: %s", err)

    hass.data[state_key] = True


def async_unload_frontend(hass: HomeAssistant) -> None:
    """Remove /precip sidebar panel when last config entry is unloaded."""
    state_key = f"{DOMAIN}_frontend_registered"
    if not hass.data.get(state_key):
        return
    try:
        async_remove_panel(hass, PANEL_URL_PATH)
    except Exception:
        pass
    hass.data.pop(state_key, None)
