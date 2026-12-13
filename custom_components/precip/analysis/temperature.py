"""Hourly temperature analysis for detecting misleading daily high temperatures."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta

from ..const import (
    MISLEADING_HIGH_DAYTIME_END_HOUR,
    MISLEADING_HIGH_DAYTIME_START_HOUR,
    MISLEADING_HIGH_MIN_DIFF_C,
)
from .units import format_temperature

MIN_DAY_HOURS_FOR_CHECK = 16


@dataclass
class MisleadingHighResult:
    """Result when a day's reported 24h high occurs outside daytime hours and is much warmer."""

    target_date: date
    day_label: str  # "today" | "tomorrow"
    window_key: str  # "<YYYY-MM-DD>_morning" | "<YYYY-MM-DD>_evening"
    daily_high_c: float
    daily_high_hour: int
    daytime_high_c: float
    daytime_high_hour: int
    noon_temp_c: float | None
    three_pm_temp_c: float | None
    diff_c: float


def _format_hour_12h(hour: int) -> str:
    """Format a 0-23 hour as '12 AM', '6 AM', '12 PM', '3 PM', etc."""
    h = hour % 24
    if h == 0:
        return "12 AM"
    if h < 12:
        return f"{h} AM"
    if h == 12:
        return "12 PM"
    return f"{h - 12} PM"


def detect_misleading_high(
    hourly_temps_c: list[tuple[datetime, float]],
    local_now: datetime,
    *,
    min_diff_c: float = MISLEADING_HIGH_MIN_DIFF_C,
    daytime_start_hour: int = MISLEADING_HIGH_DAYTIME_START_HOUR,
    daytime_end_hour: int = MISLEADING_HIGH_DAYTIME_END_HOUR,
) -> MisleadingHighResult | None:
    """Detect if the upcoming day's 24h high is misleadingly warmer than daytime hours.

    Checks only during the 6 AM (today) and 8 PM (tomorrow) local notification windows.
    """
    if not hourly_temps_c:
        return None

    if local_now.hour == 20:
        target_date = local_now.date() + timedelta(days=1)
        day_label = "tomorrow"
        window_key = f"{local_now.date().isoformat()}_evening"
    elif local_now.hour == 6:
        target_date = local_now.date()
        day_label = "today"
        window_key = f"{local_now.date().isoformat()}_morning"
    else:
        return None

    local_tz = local_now.tzinfo
    day_temps_by_hour: dict[int, float] = {}
    for dt_utc, temp_c in hourly_temps_c:
        local_dt = dt_utc.astimezone(local_tz) if local_tz else dt_utc
        if local_dt.date() == target_date:
            day_temps_by_hour[local_dt.hour] = temp_c

    if len(day_temps_by_hour) < MIN_DAY_HOURS_FOR_CHECK:
        return None

    daytime_hours = [
        (h, t)
        for h, t in day_temps_by_hour.items()
        if daytime_start_hour <= h <= daytime_end_hour
    ]
    if not daytime_hours:
        return None

    daily_high_hour, daily_high_c = max(
        day_temps_by_hour.items(), key=lambda item: item[1]
    )
    if daytime_start_hour <= daily_high_hour <= daytime_end_hour:
        return None

    daytime_high_hour, daytime_high_c = max(daytime_hours, key=lambda item: item[1])
    diff_c = daily_high_c - daytime_high_c
    if diff_c < min_diff_c:
        return None

    return MisleadingHighResult(
        target_date=target_date,
        day_label=day_label,
        window_key=window_key,
        daily_high_c=daily_high_c,
        daily_high_hour=daily_high_hour,
        daytime_high_c=daytime_high_c,
        daytime_high_hour=daytime_high_hour,
        noon_temp_c=day_temps_by_hour.get(12),
        three_pm_temp_c=day_temps_by_hour.get(15),
        diff_c=diff_c,
    )


def format_misleading_high_message(
    result: MisleadingHighResult,
    *,
    use_fahrenheit: bool = False,
) -> tuple[str, str]:
    """Build notification (title, message) for a misleading daily high."""
    day_title = "Tomorrow's" if result.day_label == "tomorrow" else "Today's"
    title = f"Misleading {day_title} High"

    reported_str = format_temperature(result.daily_high_c, use_fahrenheit)
    reported_hour_str = _format_hour_12h(result.daily_high_hour)
    daytime_str = format_temperature(result.daytime_high_c, use_fahrenheit)

    noon_3pm_parts: list[str] = []
    if result.noon_temp_c is not None:
        noon_3pm_parts.append(
            f"{format_temperature(result.noon_temp_c, use_fahrenheit)} at noon"
        )
    if result.three_pm_temp_c is not None:
        noon_3pm_parts.append(
            f"{format_temperature(result.three_pm_temp_c, use_fahrenheit)} at 3 PM"
        )

    suffix = f" ({', '.join(noon_3pm_parts)})" if noon_3pm_parts else ""
    message = (
        f"Reported high is {reported_str} at {reported_hour_str}, "
        f"but daytime high (10 AM–5 PM) is only {daytime_str}{suffix}."
    )
    return title, message
