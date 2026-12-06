"""Sensor entities for Precip (§9 & §9b)."""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, INTENSITIES, NAME, PHASES, VERSION
from .coordinator import PrecipCoordinatorData, PrecipDataUpdateCoordinator


def build_device_info(entry: ConfigEntry) -> DeviceInfo:
    """Return shared Precip service DeviceInfo."""
    return DeviceInfo(
        identifiers={(DOMAIN, entry.entry_id)},
        name=NAME,
        manufacturer="Precip",
        model="AI Radar Nowcast",
        sw_version=VERSION,
        entry_type=DeviceEntryType.SERVICE,
    )


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up Precip sensors from a config entry."""
    coordinator: PrecipDataUpdateCoordinator = hass.data[DOMAIN][entry.entry_id]
    entities: list[SensorEntity] = [
        PrecipStatusSensor(coordinator, entry),
        PrecipSeveritySensor(coordinator, entry),
        PrecipEndTimeSensor(coordinator, entry),
        PrecipEtaSensor(coordinator, entry),
        PrecipIntensitySensor(coordinator, entry),
        PrecipConfidenceSensor(coordinator, entry),
        PrecipMotionSensor(coordinator, entry),
        PrecipSummarySensor(coordinator, entry),
        PrecipAICostTodaySensor(coordinator, entry),
    ]
    async_add_entities(entities)


class BasePrecipSensor(CoordinatorEntity[PrecipDataUpdateCoordinator], SensorEntity):
    """Base class for Precip sensors."""

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator: PrecipDataUpdateCoordinator,
        entry: ConfigEntry,
        key: str,
        name: str,
    ) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{entry.entry_id}_{key}"
        self._attr_translation_key = key
        self._attr_name = name
        self._attr_device_info = build_device_info(entry)

    @property
    def snap(self) -> PrecipCoordinatorData | None:
        return self.coordinator.data


class PrecipStatusSensor(BasePrecipSensor):
    """Primary status sensor feeding both automations and custom:precip-card (§9, §9b)."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = PHASES
    _unrecorded_attributes = frozenset(
        {"forecast_timeline", "providers", "nws_alerts", "attributions"}
    )

    def __init__(self, coordinator: PrecipDataUpdateCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry, "status", "Status")

    @property
    def native_value(self) -> str | None:
        return self.snap.phase if self.snap else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        s = self.snap
        if s is None:
            return {}

        providers_list: list[dict[str, Any]] = []
        for v in s.consensus.votes:
            status_str = "online" if v.online else "offline"
            providers_list.append(
                {
                    "key": v.key,
                    "name": v.name,
                    "status": status_str,
                    "agrees": v.agrees,
                    "last_frame": v.last_frame_iso,
                    "eta": v.eta_minutes,
                    "peak_dbz": v.peak_dbz,
                }
            )

        alerts_list = [
            {
                "event": a.event,
                "severity": a.severity,
                "expires": a.expires,
                "headline": a.headline,
                "description": a.description[:600],
                "url": a.url,
                "is_warning": a.is_warning,
            }
            for a in s.nws_alerts[:5]
        ]

        timeline_list = [
            {
                "time": slot.time_iso,
                "offset_min": slot.offset_min,
                "intensity": slot.intensity,
                "dbz": slot.dbz,
            }
            for slot in s.consensus.timeline
        ]

        return {
            "event_id": s.event_id,
            "headline": s.forecast.headline,
            "details": s.forecast.details,
            "severity": s.forecast.severity,
            "severity_label": s.forecast.severity_label,
            "severity_reasons": s.forecast.severity_reasons,
            "hazards": s.forecast.hazards,
            "precip_type": s.forecast.precip_type,
            "trend": s.forecast.trend,
            "eta": s.forecast.eta_minutes,
            "duration_min": s.forecast.duration_minutes,
            "end_time": (
                s.forecast.end_time_utc.isoformat()
                if s.forecast.end_time_utc
                else None
            ),
            "end_uncertainty_min": s.forecast.end_uncertainty_min,
            "motion": s.motion_text,
            "motion_bearing": s.consensus.bearing_deg,
            "motion_speed_kmh": s.consensus.speed_kmh,
            "confidence": int(round(s.forecast.confidence * 100)),
            "camera_entity_id": "camera.precip",
            "providers": providers_list,
            "nws_alerts": alerts_list,
            "forecast_timeline": timeline_list,
            "ai": {
                "enabled": self.coordinator.build_ai_backend() is not None,
                "used": s.forecast.ai_used,
                "model": s.forecast.ai_model,
                "analyzed_at": s.forecast.ai_analyzed_at,
            },
            "last_update": s.last_update_utc.isoformat(),
            "next_update": s.next_update_utc.isoformat(),
            "snoozed_until": (
                s.snoozed_until_utc.isoformat() if s.snoozed_until_utc else None
            ),
            "attributions": s.attributions,
        }


class PrecipSeveritySensor(BasePrecipSensor):
    """Severity 0-5 sensor (§8b, §9)."""

    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator: PrecipDataUpdateCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry, "severity", "Severity")

    @property
    def native_value(self) -> int | None:
        return self.snap.forecast.severity if self.snap else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        if not self.snap:
            return {}
        return {
            "label": self.snap.forecast.severity_label,
            "reasons": self.snap.forecast.severity_reasons,
            "hazards": self.snap.forecast.hazards,
            "precip_type": self.snap.forecast.precip_type,
        }


class PrecipEndTimeSensor(BasePrecipSensor):
    """Estimated end timestamp of current or approaching precipitation (§9)."""

    _attr_device_class = SensorDeviceClass.TIMESTAMP

    def __init__(self, coordinator: PrecipDataUpdateCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry, "end_time", "End time")

    @property
    def native_value(self) -> datetime | None:
        return self.snap.forecast.end_time_utc if self.snap else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        if not self.snap:
            return {}
        return {
            "uncertainty_minutes": self.snap.forecast.end_uncertainty_min,
            "duration_minutes": self.snap.forecast.duration_minutes,
        }


class PrecipEtaSensor(BasePrecipSensor):
    """ETA duration in minutes until precipitation arrives (§9)."""

    _attr_device_class = SensorDeviceClass.DURATION
    _attr_native_unit_of_measurement = UnitOfTime.MINUTES
    _attr_state_class = SensorStateClass.MEASUREMENT

    def __init__(self, coordinator: PrecipDataUpdateCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry, "eta", "ETA")

    @property
    def native_value(self) -> int | None:
        return self.snap.forecast.eta_minutes if self.snap else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        if not self.snap or self.snap.forecast.eta_minutes is None:
            return {"arrival_time": None}
        arr = self.snap.last_update_utc + timedelta(minutes=self.snap.forecast.eta_minutes)
        return {"arrival_time": arr.isoformat()}


class PrecipIntensitySensor(BasePrecipSensor):
    """Predicted peak precipitation intensity class (§9)."""

    _attr_device_class = SensorDeviceClass.ENUM
    _attr_options = INTENSITIES

    def __init__(self, coordinator: PrecipDataUpdateCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry, "intensity", "Intensity")

    @property
    def native_value(self) -> str | None:
        return self.snap.forecast.intensity if self.snap else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        if not self.snap:
            return {}
        return {
            "peak_dbz": self.snap.consensus.peak_dbz,
            "mean_dbz": self.snap.consensus.mean_dbz,
            "trend": self.snap.forecast.trend,
        }


class PrecipConfidenceSensor(BasePrecipSensor):
    """Multi-provider consensus confidence percentage (§9)."""

    _attr_native_unit_of_measurement = PERCENTAGE
    _attr_state_class = SensorStateClass.MEASUREMENT
    _unrecorded_attributes = frozenset({"providers"})

    def __init__(self, coordinator: PrecipDataUpdateCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry, "confidence", "Confidence")

    @property
    def native_value(self) -> int | None:
        if not self.snap:
            return None
        return int(round(self.snap.forecast.confidence * 100))

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        if not self.snap:
            return {}
        return {
            "independent_agree_count": self.snap.consensus.independent_agree_count,
            "disagreement": self.snap.consensus.disagreement,
            "providers": [
                {
                    "key": v.key,
                    "online": v.online,
                    "present": v.present,
                    "eta": v.eta_minutes,
                    "peak_dbz": v.peak_dbz,
                    "bearing": v.bearing_deg,
                    "speed_kmh": v.speed_kmh,
                    "agrees": v.agrees,
                }
                for v in self.snap.consensus.votes
            ],
        }


class PrecipMotionSensor(BasePrecipSensor):
    """Storm motion vector text sensor, e.g. 'NE 40 km/h' (§9)."""

    def __init__(self, coordinator: PrecipDataUpdateCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry, "motion", "Motion")

    @property
    def native_value(self) -> str | None:
        return self.snap.motion_text if self.snap else None

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        if not self.snap:
            return {}
        return {
            "bearing": self.snap.consensus.bearing_deg,
            "speed": self.snap.consensus.speed_kmh,
            "trend": self.snap.consensus.trend,
        }


class PrecipSummarySensor(BasePrecipSensor):
    """Short plain-English AI or deterministic headline (<=255 chars) (§9)."""

    def __init__(self, coordinator: PrecipDataUpdateCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry, "summary", "Summary")

    @property
    def native_value(self) -> str | None:
        if not self.snap:
            return None
        return self.snap.forecast.headline[:255]

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        if not self.snap:
            return {}
        return {
            "details": self.snap.forecast.details,
            "ai_used": self.snap.forecast.ai_used,
            "ai_model": self.snap.forecast.ai_model,
        }


class PrecipAICostTodaySensor(BasePrecipSensor):
    """Estimated AI token spend today in USD (§6.4, §9)."""

    _attr_device_class = SensorDeviceClass.MONETARY
    _attr_native_unit_of_measurement = "USD"
    _attr_state_class = SensorStateClass.TOTAL
    _attr_suggested_display_precision = 4

    def __init__(self, coordinator: PrecipDataUpdateCoordinator, entry: ConfigEntry) -> None:
        super().__init__(coordinator, entry, "ai_cost_today", "AI cost today")

    @property
    def native_value(self) -> float | None:
        return self.snap.ai_cost_today if self.snap else 0.0

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        if not self.snap:
            return {}
        return {
            "calls": self.snap.ai_calls_today,
            "input_tokens": self.snap.ai_input_tokens_today,
            "output_tokens": self.snap.ai_output_tokens_today,
            "tokens": self.snap.ai_input_tokens_today + self.snap.ai_output_tokens_today,
        }
