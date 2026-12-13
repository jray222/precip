"""Distance and speed unit conversion and formatting helpers for Precip."""

from __future__ import annotations

from ..const import (
    KM_TO_MI,
    MI_TO_KM,
    UNIT_SYSTEM_IMPERIAL,
    UNIT_SYSTEM_METRIC,
)


def resolve_unit_system(configured: str | None, hass_is_imperial: bool) -> str:
    """Resolve configured unit_system ('auto' | 'imperial' | 'metric') to concrete system."""
    if configured == UNIT_SYSTEM_IMPERIAL:
        return UNIT_SYSTEM_IMPERIAL
    if configured == UNIT_SYSTEM_METRIC:
        return UNIT_SYSTEM_METRIC
    return UNIT_SYSTEM_IMPERIAL if hass_is_imperial else UNIT_SYSTEM_METRIC


def km_to_mi(km: float) -> float:
    """Convert kilometers to miles."""
    return km * KM_TO_MI


def mi_to_km(mi: float) -> float:
    """Convert miles to kilometers."""
    return mi * MI_TO_KM


def distance_unit_label(unit_system: str) -> str:
    """Return short distance unit label ('mi' or 'km')."""
    return "mi" if unit_system == UNIT_SYSTEM_IMPERIAL else "km"


def speed_unit_label(unit_system: str) -> str:
    """Return short speed unit label ('mph' or 'km/h')."""
    return "mph" if unit_system == UNIT_SYSTEM_IMPERIAL else "km/h"


def convert_distance(km: float, unit_system: str) -> float:
    """Convert distance from km to configured display unit."""
    if unit_system == UNIT_SYSTEM_IMPERIAL:
        return km_to_mi(km)
    return km


def convert_speed(kmh: float, unit_system: str) -> float:
    """Convert speed from km/h to configured display unit."""
    if unit_system == UNIT_SYSTEM_IMPERIAL:
        return km_to_mi(kmh)
    return kmh


def format_distance(
    km: float | None,
    unit_system: str = UNIT_SYSTEM_METRIC,
    decimals: int = 1,
) -> str:
    """Format a distance in km into '12.4 mi' or '20.0 km' (or integer if decimals=0)."""
    if km is None:
        return "—"
    val = convert_distance(km, unit_system)
    unit = distance_unit_label(unit_system)
    if decimals <= 0:
        return f"{round(val)} {unit}"
    return f"{val:.{decimals}f} {unit}"


def format_speed(
    kmh: float,
    unit_system: str = UNIT_SYSTEM_METRIC,
) -> str:
    """Format a speed in km/h into '25 mph' or '40 km/h'."""
    val = convert_speed(kmh, unit_system)
    unit = speed_unit_label(unit_system)
    return f"{round(val)} {unit}"


def c_to_f(temp_c: float) -> float:
    """Convert Celsius to Fahrenheit."""
    return (temp_c * 9.0 / 5.0) + 32.0


def format_temperature(temp_c: float, use_fahrenheit: bool = False) -> str:
    """Format a temperature in Celsius into '45°F' or '7°C'."""
    if use_fahrenheit:
        return f"{round(c_to_f(temp_c))}°F"
    return f"{round(temp_c)}°C"
