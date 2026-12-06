"""Binary sensor entities for Precip (§9)."""

from __future__ import annotations

from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import (
    CONF_PROVIDERS,
    DOMAIN,
    PHASE_APPROACHING,
    PHASE_RAINING,
    PROVIDER_INFO,
    default_providers_for_location,
)
from .coordinator import PrecipDataUpdateCoordinator
from .sensor import build_device_info


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Precip binary sensors."""
    coordinator: PrecipDataUpdateCoordinator = hass.data[DOMAIN][entry.entry_id]
    lat, lon = coordinator.get_coordinates()
    enabled_providers = list(
        coordinator.config.get(CONF_PROVIDERS)
        or default_providers_for_location(lat, lon)
    )

    entities: list[BinarySensorEntity] = [
        PrecipIncomingBinarySensor(coordinator, entry),
    ]
    for pkey in enabled_providers:
        entities.append(PrecipProviderHealthBinarySensor(coordinator, entry, pkey))

    async_add_entities(entities)


class PrecipIncomingBinarySensor(
    CoordinatorEntity[PrecipDataUpdateCoordinator], BinarySensorEntity
):
    """Binary sensor ON when precipitation is APPROACHING or RAINING (§9)."""

    _attr_has_entity_name = True
    _attr_translation_key = "precip_incoming"
    _attr_name = "Precip incoming"
    _attr_device_class = BinarySensorDeviceClass.MOISTURE

    def __init__(
        self, coordinator: PrecipDataUpdateCoordinator, entry: ConfigEntry
    ) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_precip_incoming"
        self._attr_device_info = build_device_info(entry)

    @property
    def is_on(self) -> bool | None:
        if not self.coordinator.data:
            return None
        return self.coordinator.data.phase in (PHASE_APPROACHING, PHASE_RAINING)


class PrecipProviderHealthBinarySensor(
    CoordinatorEntity[PrecipDataUpdateCoordinator], BinarySensorEntity
):
    """Diagnostic connectivity binary sensor per enabled weather/radar provider (§9)."""

    _attr_has_entity_name = True
    _attr_translation_key = "provider_health"
    _attr_device_class = BinarySensorDeviceClass.CONNECTIVITY
    _attr_entity_category = EntityCategory.DIAGNOSTIC

    def __init__(
        self,
        coordinator: PrecipDataUpdateCoordinator,
        entry: ConfigEntry,
        provider_key: str,
    ) -> None:
        super().__init__(coordinator)
        self._provider_key = provider_key
        self._attr_unique_id = f"{entry.entry_id}_provider_{provider_key}"
        self._attr_name = f"Provider {provider_key}"
        self._attr_device_info = build_device_info(entry)

    @property
    def is_on(self) -> bool | None:
        if not self.coordinator.data:
            return None
        return self.coordinator.data.provider_health.get(self._provider_key, False)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        meta = PROVIDER_INFO.get(self._provider_key, {})
        err = (
            self.coordinator.data.provider_errors.get(self._provider_key)
            if self.coordinator.data
            else None
        )
        return {
            "provider_name": meta.get("name", self._provider_key),
            "coverage": meta.get("coverage"),
            "attribution": meta.get("attribution"),
            "tos_url": meta.get("tos_url"),
            "last_error": err,
        }
