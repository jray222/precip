"""Camera entity serving the animated radar + extrapolated forecast loop (§9, §9b)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.camera import Camera
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import PrecipDataUpdateCoordinator
from .sensor import build_device_info


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up the Precip radar loop camera entity."""
    coordinator: PrecipDataUpdateCoordinator = hass.data[DOMAIN][entry.entry_id]
    async_add_entities([PrecipRadarCamera(coordinator, entry)])


class PrecipRadarCamera(Camera):
    """Camera entity exposing animated radar loop (camera.precip)."""

    _attr_has_entity_name = True
    # _attr_name = None causes HA to name the entity directly after the device ("Precip" -> camera.precip)
    _attr_name = None
    _attr_translation_key = "radar"

    def __init__(
        self, coordinator: PrecipDataUpdateCoordinator, entry: ConfigEntry
    ) -> None:
        super().__init__()
        self.coordinator = coordinator
        self._attr_unique_id = f"{entry.entry_id}_camera"
        self._attr_device_info = build_device_info(entry)
        self.content_type = "image/gif"

    async def async_added_to_hass(self) -> None:
        """Subscribe to coordinator updates."""
        await super().async_added_to_hass()
        self.async_on_remove(
            self.coordinator.async_add_listener(self._handle_coordinator_update)
        )

    @callback
    def _handle_coordinator_update(self) -> None:
        self.async_write_ha_state()

    async def async_camera_image(
        self, width: int | None = None, height: int | None = None
    ) -> bytes | None:
        """Return latest animated GIF loop bytes."""
        if not self.coordinator.data:
            return None
        return self.coordinator.data.camera_gif_bytes

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        if not self.coordinator.data:
            return {}
        return {
            "best_provider": self.coordinator.data.consensus.best_radar_provider,
            "last_update": self.coordinator.data.last_update_utc.isoformat(),
            "attributions": self.coordinator.data.attributions,
        }
