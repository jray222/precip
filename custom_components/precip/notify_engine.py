"""Midwest-tuned notification state machine with persistence, tag reuse, and NWS bypass (§8)."""

from __future__ import annotations

import logging
import re
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any

from homeassistant.core import HomeAssistant
from homeassistant.helpers.storage import Store
from homeassistant.util import dt as dt_util

from .ai.base import MergedForecast
from .analysis.consensus import ConsensusResult
from .analysis.severity import AlertSummary, NumericEnvironment
from .analysis.temperature import detect_misleading_high, format_misleading_high_message
from .const import (
    ACTION_SNOOZE,
    DEFAULT_CLICK_PATH,
    DEFAULT_LEAD_TIME_MIN,
    DEFAULT_MIN_SEVERITY,
    DEFAULT_NOTIFY_MISLEADING_HIGH,
    DEFAULT_NOTIFY_ON_END,
    DEFAULT_NWS_BYPASS,
    DEFAULT_SILENT_END_UPDATES,
    DEFAULT_SOUND_FIRST_ONLY,
    DOMAIN,
    EVENT_MERGE_WINDOW_MIN,
    EVENT_PRECIP,
    NAME,
    PHASE_APPROACHING,
    PHASE_CLEAR,
    PHASE_RAINING,
)
from .providers.nws_alerts import sanitize_weather_gov_url

_LOGGER = logging.getLogger(__name__)

STORAGE_VERSION = 1

HAZARD_LABELS: dict[str, str] = {
    "tornado": "tornado risk",
    "hail": "possible hail",
    "ice": "icing / freezing rain",
    "flooding": "localized flooding risk",
    "wind": "strong wind gusts",
    "heavy_rain": "heavy downpours",
    "snow": "snow accumulation",
    "lightning": "frequent lightning",
}


@dataclass
class SentNotification:
    """Record of a dispatched notification or control command (useful for diagnostics & tests)."""

    kind: str  # "audible" | "silent" | "bust" | "end" | "clear" | "nws"
    tag: str
    title: str
    message: str
    targets: list[str]
    data: dict[str, Any] = field(default_factory=dict)


@dataclass
class NotifyOptions:
    """Runtime configuration for NotifyEngine."""

    notify_targets: list[str] = field(default_factory=list)
    lead_time_min: int = DEFAULT_LEAD_TIME_MIN
    min_severity: int = DEFAULT_MIN_SEVERITY
    sound_only_first_or_severity_change: bool = DEFAULT_SOUND_FIRST_ONLY
    silent_end_updates: bool = DEFAULT_SILENT_END_UPDATES
    notify_on_end: bool = DEFAULT_NOTIFY_ON_END
    notify_misleading_high: bool = DEFAULT_NOTIFY_MISLEADING_HIGH
    nws_warning_bypass: bool = DEFAULT_NWS_BYPASS
    click_path: str = DEFAULT_CLICK_PATH
    use_fahrenheit: bool = False


def _parse_dt(iso_str: str | None) -> datetime | None:
    if not iso_str:
        return None
    try:
        dt = datetime.fromisoformat(iso_str)
        return dt if dt.tzinfo else dt.replace(tzinfo=UTC)
    except ValueError:
        return None


def _format_local_hhmm(dt_utc: datetime | None, local_tz=None) -> str:
    if dt_utc is None:
        return "soon"
    local_dt = dt_utc.astimezone(local_tz) if local_tz else dt_util.as_local(dt_utc)
    return local_dt.strftime("%-I:%M %p") if hasattr(local_dt, "strftime") else local_dt.isoformat()


def _precip_label(precip_type: str, title_case: bool = True) -> str:
    mapping = {
        "snow": "Snow",
        "freezing_rain": "Freezing rain",
        "mix": "Wintry mix",
    }
    word = mapping.get(precip_type, "Rain")
    return word if title_case else word.lower()


class NotifyEngine:
    """Stateful notification engine implementing §8 owner rules."""

    def __init__(self, hass: HomeAssistant, entry_id: str) -> None:
        self._hass = hass
        self._entry_id = entry_id
        self._store: Store[dict[str, Any]] = Store(
            hass, STORAGE_VERSION, f"{DOMAIN}.notify_state.{entry_id}"
        )
        self.phase: str = PHASE_CLEAR
        self.event_id: str | None = None
        self.approaching_streak: int = 0
        self.bust_streak: int = 0
        self.dry_streak: int = 0
        self.approaching_updates_sent: int = 0
        self.last_notified_end_utc: datetime | None = None
        self.last_notified_severity: int = 0
        self.last_notified_frame_iso: str | None = None
        self.last_closed_event_id: str | None = None
        self.last_closed_utc: datetime | None = None
        self.last_closed_was_raining: bool = False
        self.snoozed_event_id: str | None = None
        self.snoozed_until_utc: datetime | None = None
        self.notified_nws_ids: list[str] = []
        self.notified_misleading_high_keys: list[str] = []
        self.history: list[SentNotification] = []
        self._loaded = False

    async def async_load(self) -> None:
        """Restore persisted notification state across Home Assistant restarts."""
        if self._loaded:
            return
        stored = await self._store.async_load()
        if isinstance(stored, dict):
            self.phase = str(stored.get("phase", PHASE_CLEAR))
            self.event_id = stored.get("event_id")
            self.approaching_streak = int(stored.get("approaching_streak", 0))
            self.bust_streak = int(stored.get("bust_streak", 0))
            self.dry_streak = int(stored.get("dry_streak", 0))
            self.approaching_updates_sent = int(stored.get("approaching_updates_sent", 0))
            self.last_notified_end_utc = _parse_dt(stored.get("last_notified_end_iso"))
            self.last_notified_severity = int(stored.get("last_notified_severity", 0))
            self.last_notified_frame_iso = stored.get("last_notified_frame_iso")
            self.last_closed_event_id = stored.get("last_closed_event_id")
            self.last_closed_utc = _parse_dt(stored.get("last_closed_iso"))
            self.last_closed_was_raining = bool(stored.get("last_closed_was_raining", False))
            self.snoozed_event_id = stored.get("snoozed_event_id")
            self.snoozed_until_utc = _parse_dt(stored.get("snoozed_until_iso"))
            self.notified_nws_ids = list(stored.get("notified_nws_ids") or [])[-50:]
            self.notified_misleading_high_keys = list(
                stored.get("notified_misleading_high_keys") or []
            )[-30:]
        self._loaded = True

    async def async_save(self) -> None:
        """Persist current engine state to Home Assistant storage."""
        payload = {
            "phase": self.phase,
            "event_id": self.event_id,
            "approaching_streak": self.approaching_streak,
            "bust_streak": self.bust_streak,
            "dry_streak": self.dry_streak,
            "approaching_updates_sent": self.approaching_updates_sent,
            "last_notified_end_iso": (
                self.last_notified_end_utc.isoformat() if self.last_notified_end_utc else None
            ),
            "last_notified_severity": self.last_notified_severity,
            "last_notified_frame_iso": self.last_notified_frame_iso,
            "last_closed_event_id": self.last_closed_event_id,
            "last_closed_iso": (
                self.last_closed_utc.isoformat() if self.last_closed_utc else None
            ),
            "last_closed_was_raining": self.last_closed_was_raining,
            "snoozed_event_id": self.snoozed_event_id,
            "snoozed_until_iso": (
                self.snoozed_until_utc.isoformat() if self.snoozed_until_utc else None
            ),
            "notified_nws_ids": self.notified_nws_ids[-50:],
            "notified_misleading_high_keys": self.notified_misleading_high_keys[-30:],
        }
        await self._store.async_save(payload)

    def is_snoozed(self, now_utc: datetime | None = None) -> bool:
        """Return True if the active storm event is currently snoozed."""
        ref = now_utc or datetime.now(tz=UTC)
        if self.snoozed_until_utc is None or ref >= self.snoozed_until_utc:
            return False
        if self.snoozed_event_id and self.event_id and self.snoozed_event_id != self.event_id:
            return False
        return True

    async def async_snooze(
        self, duration_hours: float = 3.0, now_utc: datetime | None = None
    ) -> None:
        """Snooze notifications for the current storm event only (never mutes NWS warnings)."""
        ref = now_utc or datetime.now(tz=UTC)
        self.snoozed_event_id = self.event_id
        self.snoozed_until_utc = ref + timedelta(hours=max(0.1, duration_hours))
        await self.async_save()

    async def async_unsnooze(self) -> None:
        """Clear active storm snooze."""
        self.snoozed_event_id = None
        self.snoozed_until_utc = None
        await self.async_save()

    def _ensure_event_id(self, now_utc: datetime) -> tuple[str, bool]:
        """Return (event_id, merged_recent_event) applying 30-min same-event merge rule."""
        if self.event_id:
            return self.event_id, False
        if (
            self.last_closed_event_id
            and self.last_closed_utc is not None
            and (now_utc - self.last_closed_utc) <= timedelta(minutes=EVENT_MERGE_WINDOW_MIN)
        ):
            self.event_id = self.last_closed_event_id
            return self.event_id, True
        self.event_id = uuid.uuid4().hex[:8]
        return self.event_id, False

    def _build_mobile_data(
        self,
        *,
        tag: str,
        click_path: str,
        silent: bool = False,
        critical: bool = False,
        include_snooze_action: bool = True,
        nws_url: str | None = None,
    ) -> dict[str, Any]:
        """Construct cross-platform Android & iOS Home Assistant Companion payload."""
        path = click_path.strip() or DEFAULT_CLICK_PATH
        actions: list[dict[str, str]] = []
        if nws_url:
            safe_url = sanitize_weather_gov_url(nws_url)
            if safe_url:
                actions.append(
                    {
                        "action": "URI",
                        "title": "NWS details",
                        "uri": safe_url,
                    }
                )
        if include_snooze_action and not critical:
            actions.append(
                {
                    "action": ACTION_SNOOZE,
                    "title": "Snooze this storm",
                }
            )

        data: dict[str, Any] = {
            "tag": tag,
            "clickAction": path,
            "url": path,
            "notification_icon": "mdi:weather-pouring",
        }
        if actions:
            data["actions"] = actions

        if critical:
            data["ttl"] = 0
            data["priority"] = "high"
            data["importance"] = "high"
            data["channel"] = "precip_warnings"
            data["push"] = {
                "interruption-level": "critical",
                "sound": {"name": "default", "critical": 1, "volume": 1.0},
            }
        elif silent:
            data["importance"] = "low"
            data["alert_once"] = True
            data["channel"] = "precip_silent"
            data["push"] = {
                "sound": "none",
                "interruption-level": "passive",
            }
        else:
            data["ttl"] = 0
            data["priority"] = "high"
            data["importance"] = "high"
            data["channel"] = "precip_updates"
            data["push"] = {
                "interruption-level": "time-sensitive",
                "sound": "default",
            }
        return data

    async def _dispatch_to_targets(
        self,
        *,
        kind: str,
        tag: str,
        title: str,
        message: str,
        targets: list[str],
        data: dict[str, Any],
    ) -> SentNotification:
        """Call each configured notify.* target service and record the dispatch."""
        sent = SentNotification(
            kind=kind,
            tag=tag,
            title=title,
            message=message,
            targets=list(targets),
            data=data,
        )
        self.history.append(sent)
        if len(self.history) > 100:
            self.history = self.history[-100:]

        for target in targets:
            service_name = target.removeprefix("notify.").strip()
            if not service_name:
                continue
            payload: dict[str, Any] = {"message": message, "data": data}
            if message != "clear_notification":
                payload["title"] = title
            try:
                await self._hass.services.async_call(
                    "notify",
                    service_name,
                    payload,
                    blocking=False,
                )
            except Exception as err:
                _LOGGER.warning("Failed calling notify.%s: %s", service_name, err)

        return sent

    async def async_process_tick(
        self,
        *,
        consensus: ConsensusResult,
        forecast: MergedForecast,
        nws_alerts: list[AlertSummary],
        options: NotifyOptions,
        now_utc: datetime | None = None,
        frame_signature: str | None = None,
    ) -> list[SentNotification]:
        """Advance state machine for one coordinator cycle and dispatch notifications."""
        await self.async_load()
        ref_utc = now_utc or datetime.now(tz=UTC)
        dispatched: list[SentNotification] = []

        # 1. NWS Warning Bypass (§8: always notify at any phase, separate tag, never muted by snooze)
        if options.nws_warning_bypass:
            active_ids = {a.alert_id for a in nws_alerts}
            # Prune expired alert IDs while keeping active ones deduplicated
            self.notified_nws_ids = [
                aid for aid in self.notified_nws_ids if aid in active_ids
            ]
            for alert in nws_alerts:
                if not alert.is_warning:
                    continue
                if alert.alert_id in self.notified_nws_ids:
                    continue
                self.notified_nws_ids.append(alert.alert_id)
                slug = re.sub(r"[^a-zA-Z0-9_-]", "_", alert.alert_id)[-36:]
                nws_tag = f"precip_nws_{slug}"
                exp_txt = ""
                exp_dt = _parse_dt(alert.expires)
                if exp_dt:
                    exp_txt = f" until {_format_local_hhmm(exp_dt)}"
                nws_msg = f"🚨 {alert.event}{exp_txt}. {alert.headline}".strip()[:240]
                nws_data = self._build_mobile_data(
                    tag=nws_tag,
                    click_path=options.click_path,
                    critical=True,
                    include_snooze_action=False,
                    nws_url=alert.url,
                )
                sent = await self._dispatch_to_targets(
                    kind="nws",
                    tag=nws_tag,
                    title=NAME,
                    message=nws_msg,
                    targets=options.notify_targets,
                    data=nws_data,
                )
                dispatched.append(sent)

        # Evaluate storm conditions
        meets_severity = forecast.severity >= options.min_severity
        raining_now = bool(forecast.at_home and meets_severity)
        approaching_now = bool(
            not raining_now
            and forecast.precip_expected
            and forecast.eta_minutes is not None
            and 0 < forecast.eta_minutes <= options.lead_time_min
            and forecast.confidence >= 0.6
            and consensus.can_notify_approaching
            and meets_severity
        )
        still_on_way = bool(
            not raining_now
            and forecast.precip_expected
            and (
                forecast.eta_minutes is None
                or forecast.eta_minutes <= options.lead_time_min + 20
            )
            and meets_severity
        )

        within_merge_window = bool(
            self.last_closed_was_raining
            and self.last_closed_utc is not None
            and (ref_utc - self.last_closed_utc) <= timedelta(minutes=EVENT_MERGE_WINDOW_MIN)
        )

        p_title = _precip_label(forecast.precip_type, title_case=True)
        snoozed = self.is_snoozed(ref_utc)

        # 2. State machine transitions
        if self.phase == PHASE_CLEAR:
            if raining_now:
                # CLEAR -> RAINING immediately (1 tick)
                ev_id, merged_recent = self._ensure_event_id(ref_utc)
                self.phase = PHASE_RAINING
                self.approaching_streak = 0
                self.bust_streak = 0
                self.dry_streak = 0
                snoozed = self.is_snoozed(ref_utc)
                tag = f"precip_{ev_id}"
                end_str = _format_local_hhmm(forecast.end_time_utc)
                unc = forecast.end_uncertainty_min
                top_hazard = (
                    f" {HAZARD_LABELS[forecast.hazards[0]].capitalize()}."
                    if forecast.hazards and forecast.hazards[0] in HAZARD_LABELS
                    else ""
                )
                msg = (
                    f"☔ {p_title} started. Severity {forecast.severity}/5 "
                    f"{forecast.severity_label}.{top_hazard} Est. end ~{end_str} (±{unc} min)."
                )
                if not snoozed:
                    # If resuming within 30m of a just-closed raining event, update silently
                    silent_flag = bool(merged_recent)
                    data = self._build_mobile_data(
                        tag=tag, click_path=options.click_path, silent=silent_flag
                    )
                    sent = await self._dispatch_to_targets(
                        kind="silent" if silent_flag else "audible",
                        tag=tag,
                        title=NAME,
                        message=msg,
                        targets=options.notify_targets,
                        data=data,
                    )
                    dispatched.append(sent)
                self.last_notified_end_utc = forecast.end_time_utc
                self.last_notified_severity = forecast.severity
                self.last_notified_frame_iso = frame_signature

            elif approaching_now:
                if within_merge_window:
                    # Same storm restarting within 30 min: reuse event ID, suppress new APPROACHING spam
                    self._ensure_event_id(ref_utc)
                else:
                    self.approaching_streak += 1
                    if self.approaching_streak >= 2:
                        # CLEAR -> APPROACHING after 2 consecutive ticks
                        ev_id, _ = self._ensure_event_id(ref_utc)
                        self.phase = PHASE_APPROACHING
                        self.bust_streak = 0
                        self.dry_streak = 0
                        self.approaching_updates_sent = 1
                        snoozed = self.is_snoozed(ref_utc)
                        tag = f"precip_{ev_id}"
                        eta = forecast.eta_minutes or 15
                        arr_str = _format_local_hhmm(ref_utc + timedelta(minutes=eta))
                        dur = forecast.duration_minutes or 45
                        msg = (
                            f"🌧️ {p_title} in ~{eta} min (≈{arr_str}). "
                            f"Severity {forecast.severity}/5 {forecast.severity_label}. "
                            f"Lasting ~{dur} min."
                        )
                        if not snoozed:
                            data = self._build_mobile_data(
                                tag=tag, click_path=options.click_path, silent=False
                            )
                            sent = await self._dispatch_to_targets(
                                kind="audible",
                                tag=tag,
                                title=NAME,
                                message=msg,
                                targets=options.notify_targets,
                                data=data,
                            )
                            dispatched.append(sent)
                        self.last_notified_severity = forecast.severity
                        self.last_notified_frame_iso = frame_signature
            else:
                self.approaching_streak = 0

        elif self.phase == PHASE_APPROACHING:
            ev_id, _ = self._ensure_event_id(ref_utc)
            tag = f"precip_{ev_id}"
            snoozed = self.is_snoozed(ref_utc)

            if raining_now:
                # APPROACHING -> RAINING immediately (1 tick), same tag!
                self.phase = PHASE_RAINING
                self.bust_streak = 0
                self.dry_streak = 0
                end_str = _format_local_hhmm(forecast.end_time_utc)
                unc = forecast.end_uncertainty_min
                top_hazard = (
                    f" {HAZARD_LABELS[forecast.hazards[0]].capitalize()}."
                    if forecast.hazards and forecast.hazards[0] in HAZARD_LABELS
                    else ""
                )
                msg = (
                    f"☔ {p_title} started. Severity {forecast.severity}/5 "
                    f"{forecast.severity_label}.{top_hazard} Est. end ~{end_str} (±{unc} min)."
                )
                if not snoozed:
                    data = self._build_mobile_data(
                        tag=tag, click_path=options.click_path, silent=False
                    )
                    sent = await self._dispatch_to_targets(
                        kind="audible",
                        tag=tag,
                        title=NAME,
                        message=msg,
                        targets=options.notify_targets,
                        data=data,
                    )
                    dispatched.append(sent)
                self.last_notified_end_utc = forecast.end_time_utc
                self.last_notified_severity = forecast.severity
                self.last_notified_frame_iso = frame_signature

            elif still_on_way:
                # APPROACHING -> APPROACHING: update every 15-min tick (unless duplicate restart frame)
                self.bust_streak = 0
                is_duplicate_restart = (
                    frame_signature is not None
                    and frame_signature == self.last_notified_frame_iso
                )
                if not is_duplicate_restart:
                    self.approaching_updates_sent += 1
                    eta = max(5, forecast.eta_minutes or 15)
                    arr_str = _format_local_hhmm(ref_utc + timedelta(minutes=eta))
                    dur = forecast.duration_minutes or 45
                    msg = (
                        f"🌧️ {p_title} in ~{eta} min (≈{arr_str}). "
                        f"Severity {forecast.severity}/5 {forecast.severity_label}. "
                        f"Lasting ~{dur} min."
                    )
                    silent_update = bool(
                        options.sound_only_first_or_severity_change
                        and forecast.severity <= self.last_notified_severity
                    )
                    if not snoozed:
                        data = self._build_mobile_data(
                            tag=tag, click_path=options.click_path, silent=silent_update
                        )
                        sent = await self._dispatch_to_targets(
                            kind="silent" if silent_update else "audible",
                            tag=tag,
                            title=NAME,
                            message=msg,
                            targets=options.notify_targets,
                            data=data,
                        )
                        dispatched.append(sent)
                    self.last_notified_severity = forecast.severity
                    self.last_notified_frame_iso = frame_signature
            else:
                # Busted forecast hysteresis: 2 ticks in a row -> one final in-place update
                self.bust_streak += 1
                if self.bust_streak >= 2:
                    msg = f"✅ {p_title} fell apart / missed us."
                    if not snoozed:
                        data = self._build_mobile_data(
                            tag=tag,
                            click_path=options.click_path,
                            silent=True,
                            include_snooze_action=False,
                        )
                        sent = await self._dispatch_to_targets(
                            kind="bust",
                            tag=tag,
                            title=NAME,
                            message=msg,
                            targets=options.notify_targets,
                            data=data,
                        )
                        dispatched.append(sent)
                    self.last_closed_event_id = ev_id
                    self.last_closed_utc = ref_utc
                    self.last_closed_was_raining = False
                    self.phase = PHASE_CLEAR
                    self.event_id = None
                    self.approaching_streak = 0
                    self.bust_streak = 0
                    self.approaching_updates_sent = 0

        elif self.phase == PHASE_RAINING:
            ev_id, _ = self._ensure_event_id(ref_utc)
            tag = f"precip_{ev_id}"
            snoozed = self.is_snoozed(ref_utc)

            if forecast.at_home and forecast.severity >= 1:
                self.dry_streak = 0
                end_shift_min = 0.0
                if (
                    forecast.end_time_utc is not None
                    and self.last_notified_end_utc is not None
                ):
                    end_shift_min = abs(
                        (forecast.end_time_utc - self.last_notified_end_utc).total_seconds()
                    ) / 60.0
                elif (
                    forecast.end_time_utc is not None
                    and self.last_notified_end_utc is None
                ):
                    end_shift_min = 25.0

                sev_changed = forecast.severity != self.last_notified_severity

                if (end_shift_min >= 20.0 or sev_changed) and options.silent_end_updates:
                    end_str = _format_local_hhmm(forecast.end_time_utc)
                    msg = (
                        f"☔ Raining. Severity {forecast.severity}/5 "
                        f"{forecast.severity_label}. Est. end now ~{end_str}."
                    )
                    if not snoozed:
                        data = self._build_mobile_data(
                            tag=tag, click_path=options.click_path, silent=True
                        )
                        sent = await self._dispatch_to_targets(
                            kind="silent",
                            tag=tag,
                            title=NAME,
                            message=msg,
                            targets=options.notify_targets,
                            data=data,
                        )
                        dispatched.append(sent)
                    self.last_notified_end_utc = forecast.end_time_utc
                    self.last_notified_severity = forecast.severity
                    self.last_notified_frame_iso = frame_signature
            else:
                # Dry tick hysteresis: require 2 dry ticks in a row to close RAINING event
                self.dry_streak += 1
                if self.dry_streak >= 2:
                    if options.notify_on_end and not snoozed:
                        data = self._build_mobile_data(
                            tag=tag,
                            click_path=options.click_path,
                            silent=True,
                            include_snooze_action=False,
                        )
                        sent = await self._dispatch_to_targets(
                            kind="end",
                            tag=tag,
                            title=NAME,
                            message=f"🌤️ {p_title} has ended.",
                            targets=options.notify_targets,
                            data=data,
                        )
                        dispatched.append(sent)
                    else:
                        # Clear active banner silently without generating a notification
                        await self._dispatch_to_targets(
                            kind="clear",
                            tag=tag,
                            title=NAME,
                            message="clear_notification",
                            targets=options.notify_targets,
                            data={"tag": tag},
                        )

                    self.last_closed_event_id = ev_id
                    self.last_closed_utc = ref_utc
                    self.last_closed_was_raining = True
                    self.phase = PHASE_CLEAR
                    self.event_id = None
                    self.approaching_streak = 0
                    self.bust_streak = 0
                    self.dry_streak = 0
                    self.approaching_updates_sent = 0
                    self.last_notified_end_utc = None

        # 3. Always fire Home Assistant `precip_event` (§8 line 284)
        self._hass.bus.async_fire(
            EVENT_PRECIP,
            {
                "entry_id": self._entry_id,
                "phase": self.phase,
                "event_id": self.event_id,
                "eta_minutes": forecast.eta_minutes,
                "end_time": (
                    forecast.end_time_utc.isoformat() if forecast.end_time_utc else None
                ),
                "severity": forecast.severity,
                "severity_label": forecast.severity_label,
                "hazards": forecast.hazards,
                "headline": forecast.headline,
                "notifications_sent": [
                    s.kind for s in dispatched if s.kind != "clear"
                ],
            },
        )

        await self.async_save()
        return dispatched

    async def async_check_misleading_high(
        self,
        *,
        environment: NumericEnvironment | None,
        options: NotifyOptions,
        now_utc: datetime | None = None,
        local_now: datetime | None = None,
    ) -> SentNotification | None:
        """Notify at 8 PM (for tomorrow) or 6 AM (for today) if daily high is misleading."""
        await self.async_load()
        if not options.notify_misleading_high or not options.notify_targets:
            return None
        if environment is None or not environment.online or not environment.hourly_temps_c:
            return None

        ref_utc = now_utc or datetime.now(tz=UTC)
        ref_local = local_now or dt_util.as_local(ref_utc)
        result = detect_misleading_high(environment.hourly_temps_c, ref_local)
        if result is None:
            return None

        if result.window_key in self.notified_misleading_high_keys:
            return None

        self.notified_misleading_high_keys.append(result.window_key)
        self.notified_misleading_high_keys = self.notified_misleading_high_keys[-30:]

        title, message = format_misleading_high_message(
            result, use_fahrenheit=options.use_fahrenheit
        )
        tag = f"{DOMAIN}_misleading_high_{result.target_date.isoformat()}"
        data = self._build_mobile_data(
            tag=tag,
            click_path=options.click_path,
            silent=False,
            include_snooze_action=False,
        )
        sent = await self._dispatch_to_targets(
            kind="misleading_high",
            tag=tag,
            title=title,
            message=message,
            targets=options.notify_targets,
            data=data,
        )
        await self.async_save()
        return sent
