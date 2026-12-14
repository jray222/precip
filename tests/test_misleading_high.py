"""Tests for misleading daily high temperature detection and 8 PM / 6 AM notifications."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from homeassistant.core import HomeAssistant

from custom_components.precip.analysis.severity import NumericEnvironment
from custom_components.precip.analysis.temperature import (
    detect_misleading_high,
    format_misleading_high_message,
)
from custom_components.precip.notify_engine import NotifyEngine, NotifyOptions


def _build_hourly_series(
    start_local: datetime,
    temps_by_hour: dict[int, float],
    default_temp_c: float = 0.0,
    hours: int = 36,
) -> list[tuple[datetime, float]]:
    """Build (utc_dt, temp_c) pairs starting from start_local."""
    series: list[tuple[datetime, float]] = []
    for offset in range(hours):
        local_dt = start_local + timedelta(hours=offset)
        temp = temps_by_hour.get(local_dt.hour, default_temp_c)
        series.append((local_dt.astimezone(UTC), temp))
    return series


def test_detect_misleading_high_evening_for_tomorrow_midnight_high() -> None:
    """At 8 PM, a midnight spike for tomorrow followed by a cold afternoon is flagged."""
    ny = ZoneInfo("America/New_York")
    local_now = datetime(2026, 12, 13, 20, 5, tzinfo=ny)
    tomorrow = datetime(2026, 12, 14, 0, 0, tzinfo=ny)

    # 13°C (~55°F) at midnight, dropping to 1°C (~34°F) at 10 AM, 0°C (32°F) noon, -1°C (30°F) 3 PM
    hourly = _build_hourly_series(
        tomorrow,
        {0: 13.0, 1: 11.0, 2: 8.0, 10: 1.0, 12: 0.0, 15: -1.0},
        default_temp_c=-2.0,
        hours=24,
    )

    res = detect_misleading_high(hourly, local_now)
    assert res is not None
    assert res.day_label == "tomorrow"
    assert res.target_date == tomorrow.date()
    assert res.daily_high_hour == 0
    assert res.daily_high_c == 13.0
    assert res.daytime_high_c == 1.0
    assert res.noon_temp_c == 0.0
    assert res.three_pm_temp_c == -1.0

    title, msg = format_misleading_high_message(res, use_fahrenheit=True)
    assert title == "Misleading Tomorrow's High"
    assert "55°F at 12 AM" in msg
    assert "34°F" in msg
    assert "32°F at noon" in msg
    assert "30°F at 3 PM" in msg


def test_detect_misleading_high_morning_for_today_late_night_high() -> None:
    """At 6 AM, a late-night 11 PM warm front spike is also flagged for today."""
    ny = ZoneInfo("America/New_York")
    local_now = datetime(2026, 12, 14, 6, 0, tzinfo=ny)
    today = datetime(2026, 12, 14, 0, 0, tzinfo=ny)

    hourly = _build_hourly_series(
        today,
        {12: 1.0, 15: 2.0, 22: 10.0, 23: 14.0},
        default_temp_c=0.0,
        hours=24,
    )

    res = detect_misleading_high(hourly, local_now)
    assert res is not None
    assert res.day_label == "today"
    assert res.daily_high_hour == 23
    assert res.daytime_high_c == 2.0

    title, msg = format_misleading_high_message(res, use_fahrenheit=False)
    assert title == "Misleading Today's High"
    assert "14°C at 11 PM" in msg
    assert "1°C at noon" in msg
    assert "2°C at 3 PM" in msg


def test_detect_misleading_high_ignores_normal_day_and_small_diff() -> None:
    """Normal afternoon peak or small (<5°C) difference must not trigger."""
    ny = ZoneInfo("America/New_York")
    local_now = datetime(2026, 12, 14, 6, 0, tzinfo=ny)
    today = datetime(2026, 12, 14, 0, 0, tzinfo=ny)

    # Normal afternoon high at 3 PM
    normal_hourly = _build_hourly_series(
        today, {0: 2.0, 12: 10.0, 15: 12.0}, default_temp_c=4.0, hours=24
    )
    assert detect_misleading_high(normal_hourly, local_now) is None

    # Small overnight difference (1.5°C / ~2.7°F warmer at midnight than daytime)
    small_diff_hourly = _build_hourly_series(
        today, {0: 6.5, 12: 5.0, 15: 4.0}, default_temp_c=3.0, hours=24
    )
    assert detect_misleading_high(small_diff_hourly, local_now) is None

    # Moderate overnight difference (~5°F / 2.8°C warmer at midnight than daytime) triggers
    moderate_diff_hourly = _build_hourly_series(
        today, {0: 6.0, 11: 3.2, 12: 3.0, 15: 2.5}, default_temp_c=2.0, hours=24
    )
    assert detect_misleading_high(moderate_diff_hourly, local_now) is not None

    # Outside 6 AM / 8 PM windows
    afternoon_now = datetime(2026, 12, 14, 15, 0, tzinfo=ny)
    spike_hourly = _build_hourly_series(
        today, {0: 15.0, 12: 0.0, 15: -1.0}, default_temp_c=-2.0, hours=24
    )
    assert detect_misleading_high(spike_hourly, afternoon_now) is None


async def test_notify_engine_misleading_high_dedup_and_persistence(
    hass: HomeAssistant,
) -> None:
    """NotifyEngine dispatches once per 8 PM / 6 AM window and persists dedup keys."""
    calls: list[dict[str, Any]] = []

    async def _mock_notify(call) -> None:
        calls.append(dict(call.data))

    hass.services.async_register("notify", "mobile_app_pixel", _mock_notify)
    opts = NotifyOptions(
        notify_targets=["notify.mobile_app_pixel"],
        notify_misleading_high=True,
        use_fahrenheit=True,
    )

    ny = ZoneInfo("America/New_York")
    evening_local = datetime(2026, 12, 13, 20, 0, tzinfo=ny)
    tomorrow_start = datetime(2026, 12, 14, 0, 0, tzinfo=ny)
    hourly = _build_hourly_series(
        tomorrow_start,
        {0: 13.0, 10: 1.0, 12: 0.0, 15: -1.0},
        default_temp_c=-2.0,
        hours=24,
    )
    env = NumericEnvironment(online=True, hourly_temps_c=hourly)

    engine = NotifyEngine(hass, "test_misleading_high")
    sent1 = await engine.async_check_misleading_high(
        environment=env,
        options=opts,
        now_utc=evening_local.astimezone(UTC),
        local_now=evening_local,
    )
    assert sent1 is not None
    assert sent1.kind == "misleading_high"
    assert len(calls) == 1

    # Second tick in the same 8 PM hour is deduplicated
    sent2 = await engine.async_check_misleading_high(
        environment=env,
        options=opts,
        now_utc=(evening_local + timedelta(minutes=15)).astimezone(UTC),
        local_now=evening_local + timedelta(minutes=15),
    )
    assert sent2 is None
    assert len(calls) == 1

    # Reloaded engine remembers the evening notification
    reloaded = NotifyEngine(hass, "test_misleading_high")
    sent_reload = await reloaded.async_check_misleading_high(
        environment=env,
        options=opts,
        now_utc=(evening_local + timedelta(minutes=30)).astimezone(UTC),
        local_now=evening_local + timedelta(minutes=30),
    )
    assert sent_reload is None
    assert len(calls) == 1

    # Next morning at 6 AM notifies for today, reusing the same date tag
    morning_local = datetime(2026, 12, 14, 6, 0, tzinfo=ny)
    sent_morning = await reloaded.async_check_misleading_high(
        environment=env,
        options=opts,
        now_utc=morning_local.astimezone(UTC),
        local_now=morning_local,
    )
    assert sent_morning is not None
    assert sent_morning.tag == sent1.tag
    assert len(calls) == 2

    # Disabled option suppresses notification
    opts_disabled = NotifyOptions(
        notify_targets=["notify.mobile_app_pixel"],
        notify_misleading_high=False,
        use_fahrenheit=True,
    )
    sent_disabled = await reloaded.async_check_misleading_high(
        environment=env,
        options=opts_disabled,
        now_utc=datetime(2026, 12, 14, 20, 0, tzinfo=ny).astimezone(UTC),
        local_now=datetime(2026, 12, 14, 20, 0, tzinfo=ny),
    )
    assert sent_disabled is None
