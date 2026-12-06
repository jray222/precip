"""Full notification state machine tests including §12 synthetic storm replay, merge, NWS, and persistence."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from typing import Any

from homeassistant.core import HomeAssistant

from custom_components.precip.ai.base import MergedForecast
from custom_components.precip.analysis.consensus import ConsensusResult
from custom_components.precip.analysis.severity import AlertSummary
from custom_components.precip.const import PHASE_APPROACHING, PHASE_CLEAR, PHASE_RAINING
from custom_components.precip.notify_engine import NotifyEngine, NotifyOptions


def _make_step(
    *,
    present: bool,
    at_home: bool,
    eta_minutes: int | None,
    duration_minutes: int | None,
    severity: int,
    now_utc: datetime,
    end_override_utc: datetime | None = None,
) -> tuple[ConsensusResult, MergedForecast]:
    end_utc = end_override_utc
    if end_utc is None and present and duration_minutes is not None:
        end_utc = now_utc + timedelta(minutes=(eta_minutes or 0) + duration_minutes)

    consensus = ConsensusResult(
        precip_in_watch=present,
        present=present,
        at_home=at_home,
        eta_minutes=eta_minutes,
        duration_minutes=duration_minutes,
        end_minutes=(eta_minutes or 0) + (duration_minutes or 0) if present else None,
        end_uncertainty_min=15,
        peak_dbz=46.0 if present else 0.0,
        mean_dbz=38.0 if present else 0.0,
        echo_coverage_fraction=0.12 if present else 0.0,
        bearing_deg=45.0 if present else None,
        speed_kmh=42.0 if present else 0.0,
        trend="steady",
        confidence=0.88 if present else 1.0,
        disagreement=False,
        independent_agree_count=3 if present else 0,
        radar_agree_count=3 if present else 0,
        can_notify_approaching=present,
        best_radar_provider="iem_nexrad",
    )
    forecast = MergedForecast(
        precip_expected=present,
        at_home=at_home,
        eta_minutes=eta_minutes,
        duration_minutes=duration_minutes,
        end_time_utc=end_utc,
        end_uncertainty_min=15,
        intensity="heavy" if severity >= 3 else ("light" if present else "none"),
        severity=severity,
        severity_label={0: "None/Trace", 2: "Moderate", 3: "Strong"}.get(severity, "Moderate"),
        severity_reasons=["46 dBZ core on path"] if present else [],
        hazards=["heavy_rain"] if present else [],
        precip_type="rain",
        trend="steady",
        confidence=0.88 if present else 1.0,
        headline="Storm approaching" if present else "All clear",
        details="Moving NE at 42 km/h",
    )
    return consensus, forecast


async def test_synthetic_storm_replay_exact_notifications(hass: HomeAssistant) -> None:
    """§12 MUST: Synthetic replay (60 min out -> arrives -> rains 90 min -> ends).

    Must produce EXACTLY:
    - 4 audible APPROACHING updates (one per 15-min tick, same tag)
    - 1 audible RAINING notification with end estimate + severity (same tag)
    - ONLY silent updates after that (when end shifts >= 20 min)
    - 0 user notifications at the end (default).
    """
    notify_calls: list[dict[str, Any]] = []

    async def _mock_mobile_notify(call) -> None:
        notify_calls.append(dict(call.data))

    hass.services.async_register("notify", "mobile_app_pixel", _mock_mobile_notify)
    opts = NotifyOptions(
        notify_targets=["notify.mobile_app_pixel"],
        lead_time_min=60,
        min_severity=1,
    )
    engine = NotifyEngine(hass, "test_entry_replay")

    t0 = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)

    # Tick -1 (t=12:00, first detection at 60m edge -> hysteresis tick 1 of 2, stays CLEAR)
    c, f = _make_step(
        present=True, at_home=False, eta_minutes=60, duration_minutes=90, severity=3, now_utc=t0
    )
    await engine.async_process_tick(
        consensus=c, forecast=f, nws_alerts=[], options=opts, now_utc=t0, frame_signature="f0"
    )
    assert engine.phase == PHASE_CLEAR
    assert len(engine.history) == 0

    # 4 APPROACHING ticks (60m, 45m, 30m, 15m out) -> 4 audible updates with same tag
    approaching_etas = [60, 45, 30, 15]
    for i, eta in enumerate(approaching_etas, start=1):
        ts = t0 + timedelta(minutes=15 * i)
        c, f = _make_step(
            present=True,
            at_home=False,
            eta_minutes=eta,
            duration_minutes=90,
            severity=3,
            now_utc=ts,
        )
        await engine.async_process_tick(
            consensus=c,
            forecast=f,
            nws_alerts=[],
            options=opts,
            now_utc=ts,
            frame_signature=f"app_{i}",
        )
        assert engine.phase == PHASE_APPROACHING

    # Storm arrives overhead at t + 75m (rains 90 min: 6 ticks at +75, +90, +105, +120, +135, +150)
    arrival_utc = t0 + timedelta(minutes=75)
    initial_end_utc = arrival_utc + timedelta(minutes=90)
    shifted_end_utc = initial_end_utc + timedelta(minutes=25)  # +25 min shift mid-storm!

    for r_idx in range(6):
        ts = arrival_utc + timedelta(minutes=15 * r_idx)
        end_est = shifted_end_utc if r_idx >= 3 else initial_end_utc
        c, f = _make_step(
            present=True,
            at_home=True,
            eta_minutes=0,
            duration_minutes=max(15, int((end_est - ts).total_seconds() // 60)),
            severity=3,
            now_utc=ts,
            end_override_utc=end_est,
        )
        await engine.async_process_tick(
            consensus=c,
            forecast=f,
            nws_alerts=[],
            options=opts,
            now_utc=ts,
            frame_signature=f"rain_{r_idx}",
        )
        assert engine.phase == PHASE_RAINING

    # Storm ends: 2 dry ticks -> closes event with 0 user notifications (only clear_notification)
    for d_idx in range(2):
        ts = arrival_utc + timedelta(minutes=90 + 15 * d_idx)
        c, f = _make_step(
            present=False,
            at_home=False,
            eta_minutes=None,
            duration_minutes=None,
            severity=0,
            now_utc=ts,
        )
        await engine.async_process_tick(
            consensus=c,
            forecast=f,
            nws_alerts=[],
            options=opts,
            now_utc=ts,
            frame_signature=f"dry_{d_idx}",
        )

    assert engine.phase == PHASE_CLEAR

    user_notifs = [n for n in engine.history if n.kind != "clear"]
    audible = [n for n in user_notifs if n.kind == "audible"]
    silent = [n for n in user_notifs if n.kind == "silent"]
    end_notifs = [n for n in user_notifs if n.kind == "end"]
    clear_cmds = [n for n in engine.history if n.kind == "clear"]

    # Exact assertions per §12!
    assert len(audible) == 5  # 4 approaching + 1 raining start
    assert sum("in ~" in n.message for n in audible) == 4
    assert sum("started" in n.message and "Severity 3/5" in n.message for n in audible) == 1
    assert len(silent) == 1  # Only the 1 silent end-time shift >= 20 min!
    assert silent[0].data["push"]["sound"] == "none"
    assert len(end_notifs) == 0  # 0 notifications at the end!
    assert len(clear_cmds) == 1

    # All notifications across the entire storm reused the exact same tag & open /precip!
    tags = {n.tag for n in engine.history}
    assert len(tags) == 1
    for n in user_notifs:
        assert n.data["clickAction"] == "/precip"
        assert n.data["url"] == "/precip"


async def test_same_event_merge_within_30_min_and_restart_persistence(
    hass: HomeAssistant,
) -> None:
    """Rain restarting within 30 min reuses same event tag & suppresses APPROACHING spam; restart persists."""
    hass.services.async_register("notify", "mobile_app_iphone", lambda call: None)
    opts = NotifyOptions(notify_targets=["notify.mobile_app_iphone"])
    engine = NotifyEngine(hass, "entry_persist")

    t0 = datetime(2026, 12, 6, 15, 0, tzinfo=UTC)
    # Pop-up overhead rain
    c, f = _make_step(
        present=True, at_home=True, eta_minutes=0, duration_minutes=30, severity=2, now_utc=t0
    )
    await engine.async_process_tick(
        consensus=c, forecast=f, nws_alerts=[], options=opts, now_utc=t0, frame_signature="p0"
    )
    first_event_id = engine.event_id
    assert engine.phase == PHASE_RAINING

    # Simulate Home Assistant restart: brand-new NotifyEngine instance loads persisted state
    restarted = NotifyEngine(hass, "entry_persist")
    t1 = t0 + timedelta(minutes=15)
    c1, f1 = _make_step(
        present=True,
        at_home=True,
        eta_minutes=0,
        duration_minutes=15,
        severity=2,
        now_utc=t1,
        end_override_utc=t0 + timedelta(minutes=30),
    )
    sent_after_restart = await restarted.async_process_tick(
        consensus=c1,
        forecast=f1,
        nws_alerts=[],
        options=opts,
        now_utc=t1,
        frame_signature="p1",
    )
    # Must NOT re-notify after restart!
    assert restarted.event_id == first_event_id
    assert sent_after_restart == []

    # Close event with 2 dry ticks
    for idx in range(2):
        td = t0 + timedelta(minutes=30 + 15 * idx)
        cd, fd = _make_step(
            present=False, at_home=False, eta_minutes=None, duration_minutes=None, severity=0, now_utc=td
        )
        await restarted.async_process_tick(
            consensus=cd, forecast=fd, nws_alerts=[], options=opts, now_utc=td, frame_signature=f"d{idx}"
        )
    assert restarted.phase == PHASE_CLEAR
    closed_time = t0 + timedelta(minutes=45)

    # 15 min later (within 30-min merge window!), secondary band approaches -> NO new APPROACHING spam!
    for idx in range(2):
        tm = closed_time + timedelta(minutes=10 + 10 * idx)
        cm, fm = _make_step(
            present=True, at_home=False, eta_minutes=25, duration_minutes=30, severity=2, now_utc=tm
        )
        dispatched = await restarted.async_process_tick(
            consensus=cm, forecast=fm, nws_alerts=[], options=opts, now_utc=tm, frame_signature=f"m{idx}"
        )
        assert dispatched == []
        assert restarted.event_id == first_event_id


async def test_nws_warning_bypasses_snooze_and_validates_url(
    hass: HomeAssistant,
) -> None:
    """NWS warnings always notify immediately with critical priority even when snoozed (§8, §13)."""
    hass.services.async_register("notify", "mobile_app_phone", lambda call: None)
    opts = NotifyOptions(notify_targets=["notify.mobile_app_phone"], nws_warning_bypass=True)
    engine = NotifyEngine(hass, "entry_nws")
    t0 = datetime(2026, 12, 6, 18, 0, tzinfo=UTC)
    await engine.async_snooze(duration_hours=3.0, now_utc=t0)

    c, f = _make_step(
        present=False, at_home=False, eta_minutes=None, duration_minutes=None, severity=5, now_utc=t0
    )
    tor = AlertSummary(
        alert_id="nws-tor-99",
        event="Tornado Warning",
        severity="Extreme",
        headline="Tornado Warning until 6:45 PM",
        url="https://alerts.weather.gov/cap/us.php?x=1",
        is_warning=True,
    )
    dispatched = await engine.async_process_tick(
        consensus=c, forecast=f, nws_alerts=[tor], options=opts, now_utc=t0
    )
    assert len(dispatched) == 1
    assert dispatched[0].kind == "nws"
    assert dispatched[0].data["push"]["interruption-level"] == "critical"
    assert dispatched[0].data["actions"][0]["uri"].startswith("https://alerts.weather.gov")
