"""DataUpdateCoordinator orchestrating radar fetch, deterministic motion, AI verification, and notifications."""

from __future__ import annotations

import asyncio
import io
import json
import logging
import os
import re
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import numpy as np
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfLength, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.storage import Store
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator
from homeassistant.util import dt as dt_util
from PIL import Image

from .ai import (
    AIBackend,
    AIVerdict,
    AnthropicBackend,
    GeminiBackend,
    HAAITaskBackend,
    MergedForecast,
    OpenAICompatBackend,
    merge_ai_with_deterministic,
)
from .analysis.composite import build_ai_composite_png, build_camera_gif
from .analysis.consensus import (
    ConsensusResult,
    ProviderVote,
    compute_consensus,
    vote_from_motion,
)
from .analysis.lightning import (
    LightningAssessment,
    LightningObservation,
    assess_lightning,
)
from .analysis.motion import (
    ProviderMotionResult,
    analyze_provider_frames,
    format_motion_text,
)
from .analysis.severity import (
    AlertSummary,
    NumericEnvironment,
    SeverityAssessment,
    estimate_severity,
)
from .analysis.tiles import TileCache, bbox_from_center, choose_zoom
from .analysis.units import km_to_mi, resolve_unit_system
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
    DEFAULT_NOTIFY_MISLEADING_HIGH,
    DEFAULT_NOTIFY_ON_END,
    DEFAULT_NWS_BYPASS,
    DEFAULT_SILENT_END_UPDATES,
    DEFAULT_SOUND_FIRST_ONLY,
    DEFAULT_UNIT_SYSTEM,
    DEFAULT_UPDATE_INTERVAL_MIN,
    DEFAULT_WATCH_RADIUS_KM,
    DOMAIN,
    FILE_RETENTION_DAYS,
    PROVIDER_IEM_NEXRAD,
    PROVIDER_INFO,
    PROVIDER_NOAA_LIGHTNING,
    PROVIDER_NOAA_MRMS,
    PROVIDER_NWS_ALERTS,
    PROVIDER_OPENMETEO,
    PROVIDER_OPENWEATHERMAP,
    PROVIDER_RAINVIEWER,
    PROVIDER_TIMEOUT_SEC,
    PROVIDER_WEIGHTS,
    RADAR_IMAGERY_PROVIDERS,
    UNIT_SYSTEM_IMPERIAL,
    UNIT_SYSTEM_METRIC,
    default_providers_for_location,
)
from .notify_engine import NotifyEngine, NotifyOptions
from .providers import (
    IEMNexradProvider,
    NoaaLightningProvider,
    NoaaMrmsProvider,
    OpenWeatherMapProvider,
    RadarFrame,
    RadarProvider,
    RainViewerProvider,
    fetch_nws_alerts,
    fetch_openmeteo_numeric,
)

_LOGGER = logging.getLogger(__name__)


@dataclass
class PrecipCoordinatorData:
    """Complete snapshot exposed to Precip entities, camera, card, and diagnostics."""

    phase: str
    event_id: str | None
    consensus: ConsensusResult
    severity: SeverityAssessment
    forecast: MergedForecast
    environment: NumericEnvironment
    nws_alerts: list[AlertSummary]
    provider_health: dict[str, bool]
    provider_errors: dict[str, str]
    motion_text: str
    camera_gif_bytes: bytes
    composite_png_bytes: bytes | None
    ai_calls_today: int
    ai_input_tokens_today: int
    ai_output_tokens_today: int
    ai_cost_today: float
    last_update_utc: datetime
    next_update_utc: datetime
    snoozed_until_utc: datetime | None
    attributions: list[dict[str, str]] = field(default_factory=list)
    lightning: LightningAssessment = field(default_factory=LightningAssessment)
    unit_system: str = "metric"
    watch_radius_km: float = DEFAULT_WATCH_RADIUS_KM
    alert_radius_km: float = DEFAULT_ALERT_RADIUS_KM


SAFE_EVENT_KEY_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def _safe_write_bytes(path: Path, data: bytes) -> None:
    """Write bytes only when target is not a symlink."""
    if path.is_symlink() or path.parent.is_symlink():
        return
    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(str(path), flags, 0o644)
    try:
        os.write(fd, data)
    finally:
        os.close(fd)


def _sanitize_log_err(err: Exception) -> str:
    """Strip query strings or URLs from exception messages before logging (§13)."""
    msg = re.sub(r"\?[^\s'\")]+", "?<redacted>", str(err))
    return f"{type(err).__name__}: {msg[:140]}"


def _save_and_prune_events_sync(
    config_dir: str,
    media_dirs: dict[str, str],
    event_key: str,
    composite_png: bytes,
    facts: dict[str, Any],
) -> None:
    """Save storm event snapshot under /config/precip/events/ and prune files >7 days (§10, §13)."""
    if not SAFE_EVENT_KEY_RE.fullmatch(event_key):
        return
    cutoff_ts = time.time() - (FILE_RETENTION_DAYS * 86400)
    base_dir = Path(config_dir) / "precip"
    events_dir = base_dir / "events"
    if base_dir.is_symlink() or events_dir.is_symlink():
        return
    events_dir.mkdir(parents=True, exist_ok=True)

    png_path = events_dir / f"{event_key}.png"
    json_path = events_dir / f"{event_key}.json"
    if not png_path.exists() and not png_path.is_symlink() and not json_path.is_symlink():
        _safe_write_bytes(png_path, composite_png)
        _safe_write_bytes(
            json_path, json.dumps(facts, indent=2, default=str).encode("utf-8")
        )

    # Prune old files under /config/precip/ and /media/precip/
    prune_dirs = [events_dir, base_dir]
    local_media = media_dirs.get("local") or ("/media" if os.path.isdir("/media") else None)
    if local_media:
        prune_dirs.append(Path(local_media) / "precip")

    for d in prune_dirs:
        if d.is_symlink() or not d.is_dir():
            continue
        for child in d.iterdir():
            if child.is_symlink():
                continue
            if child.is_file() and child.suffix in (".png", ".gif", ".json"):
                if child.name == "benchmark_report.json":
                    continue
                try:
                    if child.stat().st_mtime < cutoff_ts:
                        child.unlink(missing_ok=True)
                except OSError:
                    pass


def _generate_synthetic_benchmark_fixture_sync() -> tuple[bytes, dict[str, Any]]:
    """Build a realistic synthetic approaching storm PNG + facts when no saved real events exist yet."""
    grid = np.zeros((256, 256), dtype=np.float32)
    yy, xx = np.ogrid[:256, :256]
    # Approaching SW convective line with 48 dBZ core heading NE toward home
    dist = np.sqrt((xx - 88.0) ** 2 + (yy - 168.0) ** 2)
    grid = np.where(dist < 34.0, 48.0 - dist * 0.65, 0.0).astype(np.float32)
    now = datetime.now(tz=UTC)
    frames = [
        (now - timedelta(minutes=20), np.roll(grid, (-12, 12), axis=(1, 0))),
        (now - timedelta(minutes=10), np.roll(grid, (-6, 6), axis=(1, 0))),
        (now, grid),
    ]
    png = build_ai_composite_png(
        frames=frames,
        provider_name="Synthetic Benchmark Storm",
        watch_radius_km=80.0,
        alert_radius_km=25.0,
        bearing_deg=45.0,
        speed_kmh=42.0,
    )
    facts = {
        "consensus": {
            "present": True,
            "at_home": False,
            "eta_minutes": 35,
            "duration_minutes": 50,
            "peak_dbz": 48.0,
            "bearing_deg": 45.0,
            "speed_kmh": 42.0,
            "trend": "intensifying",
            "confidence": 0.88,
        },
        "deterministic_severity": {
            "severity": 3,
            "label": "Strong",
            "hazards": ["heavy_rain"],
            "precip_type": "rain",
        },
        "environment": {"temperature_c": 18.5, "wind_gusts_kmh": 48.0, "cape_j_kg": 1200.0},
        "nws_alerts": [],
    }
    return png, facts


class PrecipDataUpdateCoordinator(DataUpdateCoordinator[PrecipCoordinatorData]):
    """Coordinator managing 15-minute multi-radar cycles, AI gating, and notifications."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.entry = entry
        merged_cfg = {**entry.data, **entry.options}
        interval_min = int(
            merged_cfg.get(CONF_UPDATE_INTERVAL_MIN, DEFAULT_UPDATE_INTERVAL_MIN)
        )
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_{entry.entry_id}",
            update_interval=timedelta(minutes=max(5, min(60, interval_min))),
        )
        self.tile_cache = TileCache()
        self.notify_engine = NotifyEngine(hass, entry.entry_id)
        self._cost_store: Store[dict[str, Any]] = Store(
            hass, 1, f"{DOMAIN}.ai_usage.{entry.entry_id}"
        )
        self._usage_loaded = False
        self._usage_day: str = ""
        self.ai_calls_today: int = 0
        self.ai_input_tokens_today: int = 0
        self.ai_output_tokens_today: int = 0
        self.ai_cost_today: float = 0.0
        self._force_ai_once: bool = False
        self._providers_cache: dict[str, RadarProvider] = {}
        self._lightning_provider: NoaaLightningProvider | None = None

    @property
    def config(self) -> dict[str, Any]:
        """Merged config entry data and options."""
        return {**self.entry.data, **self.entry.options}

    def get_unit_system(self) -> str:
        """Resolve configured distance/speed unit system ('imperial' or 'metric')."""
        configured = self.config.get(CONF_UNIT_SYSTEM, DEFAULT_UNIT_SYSTEM)
        units = getattr(self.hass.config, "units", None)
        hass_is_imperial = bool(
            units is not None
            and getattr(units, "length_unit", None) == UnitOfLength.MILES
        )
        return resolve_unit_system(configured, hass_is_imperial)

    def _get_lightning_provider(self) -> NoaaLightningProvider:
        if self._lightning_provider is None:
            session = async_get_clientsession(self.hass)
            self._lightning_provider = NoaaLightningProvider(
                session, self.hass.async_add_executor_job
            )
        return self._lightning_provider

    def get_coordinates(self) -> tuple[float, float]:
        """Return configured coordinates or Home Assistant zone.home coordinates."""
        cfg = self.config
        lat = cfg.get(CONF_LATITUDE)
        lon = cfg.get(CONF_LONGITUDE)
        if lat is not None and lon is not None:
            return float(lat), float(lon)
        return float(self.hass.config.latitude), float(self.hass.config.longitude)

    async def _ensure_usage_loaded(self) -> None:
        today_str = dt_util.now().strftime("%Y-%m-%d")
        if not self._usage_loaded:
            stored = await self._cost_store.async_load()
            if isinstance(stored, dict) and stored.get("day") == today_str:
                self._usage_day = today_str
                self.ai_calls_today = int(stored.get("calls", 0))
                self.ai_input_tokens_today = int(stored.get("in_tokens", 0))
                self.ai_output_tokens_today = int(stored.get("out_tokens", 0))
                self.ai_cost_today = float(stored.get("cost", 0.0))
            else:
                self._usage_day = today_str
            self._usage_loaded = True
        elif self._usage_day != today_str:
            self._usage_day = today_str
            self.ai_calls_today = 0
            self.ai_input_tokens_today = 0
            self.ai_output_tokens_today = 0
            self.ai_cost_today = 0.0
            await self._save_usage()

    async def _save_usage(self) -> None:
        await self._cost_store.async_save(
            {
                "day": self._usage_day,
                "calls": self.ai_calls_today,
                "in_tokens": self.ai_input_tokens_today,
                "out_tokens": self.ai_output_tokens_today,
                "cost": round(self.ai_cost_today, 6),
            }
        )

    def _get_radar_provider(self, key: str) -> RadarProvider | None:
        """Instantiate or reuse a radar provider instance."""
        session = async_get_clientsession(self.hass)
        owm_key = self.config.get(CONF_OWM_API_KEY)
        if key in self._providers_cache:
            prov = self._providers_cache[key]
            if key == PROVIDER_OPENWEATHERMAP:
                prov._api_key = owm_key
            return prov

        runner = self.hass.async_add_executor_job
        if key == PROVIDER_RAINVIEWER:
            prov = RainViewerProvider(session, self.tile_cache, runner)
        elif key == PROVIDER_IEM_NEXRAD:
            prov = IEMNexradProvider(session, self.tile_cache, runner)
        elif key == PROVIDER_NOAA_MRMS:
            prov = NoaaMrmsProvider(session, self.tile_cache, runner)
        elif key == PROVIDER_OPENWEATHERMAP:
            prov = OpenWeatherMapProvider(session, self.tile_cache, runner, api_key=owm_key)
        else:
            return None

        self._providers_cache[key] = prov
        return prov

    def build_ai_backend(self) -> AIBackend | None:
        """Build the configured AI backend (or None if disabled)."""
        cfg = self.config
        backend_type = cfg.get(CONF_AI_BACKEND, AI_BACKEND_NONE)
        if backend_type == AI_BACKEND_NONE or not backend_type:
            return None

        session = async_get_clientsession(self.hass)
        if backend_type == AI_BACKEND_HA_AI_TASK:
            return HAAITaskBackend(self.hass, cfg.get(CONF_AI_TASK_ENTITY))
        if backend_type == AI_BACKEND_GEMINI:
            api_key = str(cfg.get(CONF_AI_API_KEY) or "").strip()
            if not api_key:
                return None
            model = str(cfg.get(CONF_AI_MODEL) or "gemini-2.5-flash-lite")
            return GeminiBackend(session, api_key=api_key, model=model)
        if backend_type == AI_BACKEND_ANTHROPIC:
            api_key = str(cfg.get(CONF_AI_API_KEY) or "").strip()
            if not api_key:
                return None
            model = str(cfg.get(CONF_AI_MODEL) or "claude-haiku-4-5")
            return AnthropicBackend(session, api_key=api_key, model=model)
        if backend_type == AI_BACKEND_OPENAI_COMPAT:
            model = str(cfg.get(CONF_AI_MODEL) or "gpt-4o-mini")
            api_key = str(cfg.get(CONF_AI_API_KEY) or "")
            base_url = str(cfg.get(CONF_AI_BASE_URL) or "https://api.openai.com/v1")
            return OpenAICompatBackend(
                session, model=model, api_key=api_key, base_url=base_url
            )
        return None

    async def async_analyze_now(self, force_ai: bool = False) -> None:
        """Trigger an immediate coordinator refresh, optionally forcing AI analysis."""
        if force_ai:
            self._force_ai_once = True
        await self.async_refresh()

    async def _async_update_data(self) -> PrecipCoordinatorData:
        """Execute one full multi-provider radar + deterministic + gated-AI + notify cycle."""
        await self._ensure_usage_loaded()
        force_ai = self._force_ai_once
        self._force_ai_once = False

        cfg = self.config
        lat, lon = self.get_coordinates()
        unit_system = self.get_unit_system()
        watch_km = float(cfg.get(CONF_WATCH_RADIUS_KM, DEFAULT_WATCH_RADIUS_KM))
        alert_km = float(cfg.get(CONF_ALERT_RADIUS_KM, DEFAULT_ALERT_RADIUS_KM))
        enabled_providers: list[str] = list(
            cfg.get(CONF_PROVIDERS) or default_providers_for_location(lat, lon)
        )

        bbox = bbox_from_center(lat, lon, watch_km)
        zoom = choose_zoom(lat, watch_km, max_zoom=8, target_px=512)
        now_utc = datetime.now(tz=UTC)
        session = async_get_clientsession(self.hass)

        provider_health: dict[str, bool] = {}
        provider_errors: dict[str, str] = {}
        frames_by_provider: dict[str, list[RadarFrame]] = {}
        motion_by_provider: dict[str, ProviderMotionResult] = {}
        votes: list[ProviderVote] = []
        env = NumericEnvironment(online=False)
        nws_alerts: list[AlertSummary] = []
        lightning_obs = LightningObservation(online=False)

        # Build parallel tasks with strict 20s per-provider timeout (§4)
        async def _run_radar(pkey: str) -> tuple[str, list[RadarFrame]]:
            prov = self._get_radar_provider(pkey)
            if prov is None:
                return pkey, []
            async with asyncio.timeout(PROVIDER_TIMEOUT_SEC):
                frames = await prov.async_get_frames(bbox, zoom=zoom, count=6)
                return pkey, frames

        async def _run_openmeteo() -> tuple[ProviderVote, NumericEnvironment]:
            async with asyncio.timeout(PROVIDER_TIMEOUT_SEC):
                return await fetch_openmeteo_numeric(session, lat, lon, now_utc=now_utc)

        async def _run_nws() -> list[AlertSummary]:
            async with asyncio.timeout(PROVIDER_TIMEOUT_SEC):
                return await fetch_nws_alerts(session, lat, lon)

        async def _run_lightning() -> LightningObservation:
            prov = self._get_lightning_provider()
            async with asyncio.timeout(PROVIDER_TIMEOUT_SEC):
                return await prov.async_get_observation(
                    bbox=bbox,
                    watch_radius_km=watch_km,
                    alert_radius_km=alert_km,
                    now_utc=now_utc,
                )

        task_keys: list[str] = []
        coros: list[Any] = []
        for pkey in enabled_providers:
            if pkey in RADAR_IMAGERY_PROVIDERS:
                task_keys.append(pkey)
                coros.append(_run_radar(pkey))
            elif pkey == PROVIDER_OPENMETEO:
                task_keys.append(pkey)
                coros.append(_run_openmeteo())
            elif pkey == PROVIDER_NWS_ALERTS:
                task_keys.append(pkey)
                coros.append(_run_nws())
            elif pkey == PROVIDER_NOAA_LIGHTNING:
                task_keys.append(pkey)
                coros.append(_run_lightning())

        raw_results = await asyncio.gather(*coros, return_exceptions=True)

        # Analyze radar motion in executor and collect votes
        for pkey, res in zip(task_keys, raw_results, strict=False):
            if isinstance(res, Exception):
                _LOGGER.warning(
                    "Provider %s fetch failed: %s", pkey, _sanitize_log_err(res)
                )
                provider_health[pkey] = False
                provider_errors[pkey] = type(res).__name__
                if pkey in RADAR_IMAGERY_PROVIDERS or pkey == PROVIDER_OPENMETEO:
                    votes.append(
                        ProviderVote(
                            key=pkey,
                            name=PROVIDER_INFO.get(pkey, {}).get("name", pkey),
                            weight=PROVIDER_WEIGHTS.get(pkey, 0.5),
                            online=False,
                            is_radar=pkey in RADAR_IMAGERY_PROVIDERS,
                        )
                    )
                continue

            if pkey in RADAR_IMAGERY_PROVIDERS:
                _, p_frames = res
                if not p_frames:
                    provider_health[pkey] = False
                    provider_errors[pkey] = "no_frames"
                    votes.append(
                        ProviderVote(
                            key=pkey,
                            name=PROVIDER_INFO.get(pkey, {}).get("name", pkey),
                            weight=PROVIDER_WEIGHTS.get(pkey, 0.5),
                            online=False,
                            is_radar=True,
                        )
                    )
                else:
                    provider_health[pkey] = True
                    frames_by_provider[pkey] = p_frames
                    frame_tuples = [(f.timestamp, f.intensity_grid) for f in p_frames]
                    motion_res = await self.hass.async_add_executor_job(
                        analyze_provider_frames,
                        pkey,
                        frame_tuples,
                        watch_km,
                        alert_km,
                        now_utc,
                    )
                    motion_by_provider[pkey] = motion_res
                    votes.append(vote_from_motion(motion_res))

            elif pkey == PROVIDER_OPENMETEO:
                om_vote, om_env = res
                provider_health[pkey] = True
                env = om_env
                votes.append(om_vote)

            elif pkey == PROVIDER_NWS_ALERTS:
                provider_health[pkey] = True
                nws_alerts = res

            elif pkey == PROVIDER_NOAA_LIGHTNING:
                provider_health[pkey] = True
                lightning_obs = res

        has_nws_warning = any(a.is_warning for a in nws_alerts)
        consensus = compute_consensus(
            votes,
            motion_by_provider=motion_by_provider,
            has_nws_warning=has_nws_warning,
        )
        lightning = assess_lightning(
            observation=lightning_obs,
            env=env,
            peak_dbz=consensus.peak_dbz,
            present=consensus.present,
            precip_in_watch=consensus.precip_in_watch,
            storm_bearing_deg=consensus.bearing_deg,
            alert_radius_km=alert_km,
            watch_radius_km=watch_km,
            nws_alerts=nws_alerts,
        )
        severity = estimate_severity(
            peak_dbz=consensus.peak_dbz,
            mean_dbz=consensus.mean_dbz,
            echo_coverage_fraction=consensus.echo_coverage_fraction,
            speed_kmh=consensus.speed_kmh,
            present=consensus.present,
            env=env,
            nws_alerts=nws_alerts,
            unit_system=unit_system,
            lightning_in_alert=lightning.strikes_in_alert,
            lightning_closest_km=lightning.closest_km,
            lightning_probability=lightning.probability,
        )
        lightning_points = [
            (c.x_frac, c.y_frac, c.intensity) for c in lightning.cells
        ]

        # Pick best radar frames for camera loop & AI composite
        best_key = consensus.best_radar_provider
        best_frames = (
            [(f.timestamp, f.intensity_grid) for f in frames_by_provider.get(best_key, [])]
            if best_key
            else []
        )
        best_extrapolated = (
            motion_by_provider[best_key].extrapolated_grids
            if best_key and best_key in motion_by_provider
            else []
        )
        best_provider_name = (
            PROVIDER_INFO.get(best_key, {}).get("name", best_key)
            if best_key
            else "Precip Radar"
        )

        # Build animated GIF for camera.precip in executor
        camera_gif_bytes = await self.hass.async_add_executor_job(
            lambda: build_camera_gif(
                real_frames=best_frames,
                extrapolated_grids=best_extrapolated,
                provider_name=best_provider_name,
                watch_radius_km=watch_km,
                alert_radius_km=alert_km,
                bearing_deg=consensus.bearing_deg,
                speed_kmh=consensus.speed_kmh,
                unit_system=unit_system,
                lightning_points=lightning_points,
            )
        )

        # §2 CORE DESIGN PRINCIPLE: Gate AI strictly on precip_in_watch OR disagreement (or manual force_ai)
        should_call_ai = bool(
            force_ai or consensus.precip_in_watch or consensus.disagreement
        )
        ai_backend = self.build_ai_backend()
        ai_verdict: AIVerdict | None = None
        composite_png_bytes: bytes | None = None

        facts_payload: dict[str, Any] = {
            "unit_system": unit_system,
            "consensus": {
                "present": consensus.present,
                "at_home": consensus.at_home,
                "eta_minutes": consensus.eta_minutes,
                "duration_minutes": consensus.duration_minutes,
                "peak_dbz": consensus.peak_dbz,
                "mean_dbz": consensus.mean_dbz,
                "bearing_deg": consensus.bearing_deg,
                "speed_kmh": consensus.speed_kmh,
                "speed_mph": round(km_to_mi(consensus.speed_kmh), 1),
                "trend": consensus.trend,
                "confidence": consensus.confidence,
                "disagreement": consensus.disagreement,
            },
            "lightning": {
                "probability": lightning.probability,
                "risk_level": lightning.risk_level,
                "strikes_in_watch": lightning.strikes_in_watch,
                "strikes_in_alert": lightning.strikes_in_alert,
                "closest_km": lightning.closest_km,
                "closest_mi": (
                    round(km_to_mi(lightning.closest_km), 1)
                    if lightning.closest_km is not None
                    else None
                ),
                "closest_direction": lightning.closest_bearing_cardinal,
                "trend": lightning.trend,
            },
            "providers": [
                {
                    "key": v.key,
                    "online": v.online,
                    "present": v.present,
                    "eta_minutes": v.eta_minutes,
                    "peak_dbz": v.peak_dbz,
                    "bearing_deg": v.bearing_deg,
                    "speed_kmh": v.speed_kmh,
                    "agrees": v.agrees,
                }
                for v in consensus.votes
            ],
            "deterministic_severity": {
                "severity": severity.severity,
                "label": severity.severity_label,
                "reasons": severity.severity_reasons,
                "hazards": severity.hazards,
                "precip_type": severity.precip_type,
            },
            "environment": {
                "temperature_c": env.temperature_c,
                "dewpoint_c": env.dewpoint_c,
                "precip_next_hour_mm": env.precip_next_hour_mm,
                "snowfall_next_hour_cm": env.snowfall_next_hour_cm,
                "freezing_rain_mm": env.freezing_rain_mm,
                "wind_gusts_kmh": env.wind_gusts_kmh,
                "cape_j_kg": env.cape_j_kg,
            },
            "nws_alerts": [
                {
                    "event": a.event[:80],
                    "severity": a.severity[:32],
                    "expires": a.expires,
                    "headline": a.headline[:160],
                }
                for a in nws_alerts[:3]
            ],
        }

        if should_call_ai:
            composite_png_bytes = await self.hass.async_add_executor_job(
                lambda: build_ai_composite_png(
                    frames=best_frames,
                    provider_name=best_provider_name,
                    watch_radius_km=watch_km,
                    alert_radius_km=alert_km,
                    bearing_deg=consensus.bearing_deg,
                    speed_kmh=consensus.speed_kmh,
                    unit_system=unit_system,
                    lightning_points=lightning_points,
                )
            )
            # Archive storm snapshot for precip.benchmark_ai (§10) & prune >7d files (§13)
            if consensus.present:
                event_slot = now_utc.strftime("%Y%m%d_%H")
                media_dirs = dict(getattr(self.hass.config, "media_dirs", {}) or {})
                await self.hass.async_add_executor_job(
                    _save_and_prune_events_sync,
                    self.hass.config.config_dir,
                    media_dirs,
                    f"storm_{event_slot}",
                    composite_png_bytes,
                    facts_payload,
                )

            if ai_backend is not None:
                try:
                    ai_verdict = await ai_backend.async_analyze(
                        composite_png_bytes, facts_payload
                    )
                    price_in = float(cfg.get(CONF_AI_PRICE_IN, DEFAULT_AI_PRICE_IN))
                    price_out = float(cfg.get(CONF_AI_PRICE_OUT, DEFAULT_AI_PRICE_OUT))
                    call_cost = (
                        (ai_verdict.input_tokens / 1_000_000.0) * price_in
                        + (ai_verdict.output_tokens / 1_000_000.0) * price_out
                    )
                    self.ai_calls_today += 1
                    self.ai_input_tokens_today += ai_verdict.input_tokens
                    self.ai_output_tokens_today += ai_verdict.output_tokens
                    self.ai_cost_today = round(self.ai_cost_today + call_cost, 6)
                    await self._save_usage()
                except Exception as err:
                    _LOGGER.warning(
                        "AI backend (%s) failed or timed out (%s); falling back to deterministic forecast.",
                        ai_backend.name,
                        _sanitize_log_err(err),
                    )

        merged = merge_ai_with_deterministic(
            consensus=consensus,
            severity_assessment=severity,
            alerts=nws_alerts,
            ai_verdict=ai_verdict,
            now_utc=now_utc,
            local_now=dt_util.as_local(now_utc),
            unit_system=unit_system,
        )

        configured_unit = cfg.get(CONF_UNIT_SYSTEM)
        if configured_unit == UNIT_SYSTEM_IMPERIAL:
            use_fahrenheit = True
        elif configured_unit == UNIT_SYSTEM_METRIC:
            use_fahrenheit = False
        else:
            units = getattr(self.hass.config, "units", None)
            temp_unit = getattr(units, "temperature_unit", None)
            use_fahrenheit = (
                temp_unit == UnitOfTemperature.FAHRENHEIT
                if temp_unit is not None
                else unit_system == UNIT_SYSTEM_IMPERIAL
            )

        notify_opts = NotifyOptions(
            notify_targets=list(cfg.get(CONF_NOTIFY_TARGETS) or []),
            lead_time_min=int(cfg.get(CONF_LEAD_TIME_MIN, DEFAULT_LEAD_TIME_MIN)),
            min_severity=int(cfg.get(CONF_MIN_SEVERITY, DEFAULT_MIN_SEVERITY)),
            sound_only_first_or_severity_change=bool(
                cfg.get(CONF_SOUND_FIRST_ONLY, DEFAULT_SOUND_FIRST_ONLY)
            ),
            silent_end_updates=bool(
                cfg.get(CONF_SILENT_END_UPDATES, DEFAULT_SILENT_END_UPDATES)
            ),
            notify_on_end=bool(cfg.get(CONF_NOTIFY_ON_END, DEFAULT_NOTIFY_ON_END)),
            notify_misleading_high=bool(
                cfg.get(CONF_NOTIFY_MISLEADING_HIGH, DEFAULT_NOTIFY_MISLEADING_HIGH)
            ),
            nws_warning_bypass=bool(cfg.get(CONF_NWS_BYPASS, DEFAULT_NWS_BYPASS)),
            click_path=str(cfg.get(CONF_CLICK_PATH, DEFAULT_CLICK_PATH)),
            use_fahrenheit=use_fahrenheit,
        )

        frame_sig = (
            best_frames[-1][0].isoformat()
            if best_frames
            else now_utc.strftime("%Y-%m-%dT%H:%M")
        )
        local_now = dt_util.as_local(now_utc)
        await self.notify_engine.async_process_tick(
            consensus=consensus,
            forecast=merged,
            nws_alerts=nws_alerts,
            options=notify_opts,
            now_utc=now_utc,
            frame_signature=frame_sig,
        )
        await self.notify_engine.async_check_misleading_high(
            environment=env,
            options=notify_opts,
            now_utc=now_utc,
            local_now=local_now,
        )

        interval = self.update_interval or timedelta(minutes=DEFAULT_UPDATE_INTERVAL_MIN)
        next_utc = now_utc + interval

        attributions = [
            {
                "provider": pkey,
                "name": PROVIDER_INFO[pkey]["name"],
                "attribution": PROVIDER_INFO[pkey]["attribution"],
                "tos_url": PROVIDER_INFO[pkey]["tos_url"],
            }
            for pkey in enabled_providers
            if pkey in PROVIDER_INFO
        ]

        return PrecipCoordinatorData(
            phase=self.notify_engine.phase,
            event_id=self.notify_engine.event_id,
            consensus=consensus,
            severity=severity,
            forecast=merged,
            environment=env,
            nws_alerts=nws_alerts,
            provider_health=provider_health,
            provider_errors=provider_errors,
            motion_text=format_motion_text(
                consensus.bearing_deg, consensus.speed_kmh, unit_system=unit_system
            ),
            camera_gif_bytes=camera_gif_bytes,
            composite_png_bytes=composite_png_bytes,
            ai_calls_today=self.ai_calls_today,
            ai_input_tokens_today=self.ai_input_tokens_today,
            ai_output_tokens_today=self.ai_output_tokens_today,
            ai_cost_today=round(self.ai_cost_today, 4),
            last_update_utc=now_utc,
            next_update_utc=next_utc,
            snoozed_until_utc=(
                self.notify_engine.snoozed_until_utc
                if self.notify_engine.is_snoozed(now_utc)
                else None
            ),
            attributions=attributions,
            lightning=lightning,
            unit_system=unit_system,
            watch_radius_km=watch_km,
            alert_radius_km=alert_km,
        )

    async def async_benchmark_ai(self, max_events: int = 5) -> dict[str, Any]:
        """Run saved storm events + synthetic fixture across configured AI backends (§10)."""
        events_dir = Path(self.hass.config.config_dir) / "precip" / "events"

        def _load_saved_events_sync() -> list[tuple[str, bytes, dict[str, Any]]]:
            loaded: list[tuple[str, bytes, dict[str, Any]]] = []
            if events_dir.is_dir() and not events_dir.is_symlink():
                base_resolved = events_dir.resolve()
                json_files = sorted(
                    (p for p in events_dir.glob("*.json") if not p.is_symlink()),
                    key=lambda p: p.stat().st_mtime,
                    reverse=True,
                )[: max(1, max_events)]
                for jf in json_files:
                    pf = jf.with_suffix(".png")
                    if pf.is_symlink() or not pf.is_file():
                        continue
                    if (
                        not jf.resolve().is_relative_to(base_resolved)
                        or not pf.resolve().is_relative_to(base_resolved)
                    ):
                        continue
                    try:
                        raw_png = pf.read_bytes()
                        Image.open(io.BytesIO(raw_png)).verify()
                        loaded.append(
                            (
                                jf.stem,
                                raw_png,
                                json.loads(jf.read_text(encoding="utf-8")),
                            )
                        )
                    except Exception:
                        continue
            if not loaded:
                syn_png, syn_facts = _generate_synthetic_benchmark_fixture_sync()
                loaded.append(("synthetic_approaching_storm", syn_png, syn_facts))
            return loaded

        cases = await self.hass.async_add_executor_job(_load_saved_events_sync)

        # Discover all candidate backends: every HA ai_task entity + configured direct backend
        backends: list[AIBackend] = []
        if self.hass.services.has_service("ai_task", "generate_data"):
            ai_task_entities = [
                st.entity_id
                for st in self.hass.states.async_all("ai_task")
            ]
            if ai_task_entities:
                for eid in ai_task_entities:
                    backends.append(HAAITaskBackend(self.hass, eid))
            else:
                backends.append(HAAITaskBackend(self.hass, None))

        configured = self.build_ai_backend()
        if configured is not None and all(
            b.model_label != configured.model_label for b in backends
        ):
            backends.append(configured)

        price_in = float(self.config.get(CONF_AI_PRICE_IN, DEFAULT_AI_PRICE_IN))
        price_out = float(self.config.get(CONF_AI_PRICE_OUT, DEFAULT_AI_PRICE_OUT))

        results: list[dict[str, Any]] = []
        for backend in backends:
            case_runs: list[dict[str, Any]] = []
            agreements = 0
            total_latency = 0
            total_in = 0
            total_out = 0
            for case_name, png_bytes, facts in cases:
                det_present = bool(facts.get("consensus", {}).get("present", False))
                det_eta = facts.get("consensus", {}).get("eta_minutes")
                try:
                    verdict = await backend.async_analyze(png_bytes, facts)
                    eta_ok = (
                        det_eta is None
                        or verdict.eta_minutes is None
                        or abs(int(det_eta) - int(verdict.eta_minutes)) <= 15
                    )
                    matched = (verdict.precip_expected == det_present) and eta_ok
                    if matched:
                        agreements += 1
                    total_latency += verdict.latency_ms
                    total_in += verdict.input_tokens
                    total_out += verdict.output_tokens
                    case_runs.append(
                        {
                            "event": case_name,
                            "status": "ok",
                            "matched_deterministic": matched,
                            "eta_minutes": verdict.eta_minutes,
                            "severity": verdict.severity,
                            "headline": verdict.headline,
                            "latency_ms": verdict.latency_ms,
                            "input_tokens": verdict.input_tokens,
                            "output_tokens": verdict.output_tokens,
                        }
                    )
                except Exception as err:
                    case_runs.append(
                        {
                            "event": case_name,
                            "status": "error",
                            "error": _sanitize_log_err(err),
                        }
                    )

            est_cost = (total_in / 1_000_000.0) * price_in + (
                total_out / 1_000_000.0
            ) * price_out
            ok_count = sum(1 for r in case_runs if r["status"] == "ok")
            results.append(
                {
                    "backend": backend.name,
                    "model": backend.model_label,
                    "cases_tested": len(cases),
                    "cases_succeeded": ok_count,
                    "agreement_rate": round(agreements / max(1, len(cases)), 2),
                    "avg_latency_ms": int(total_latency / max(1, ok_count)) if ok_count else None,
                    "total_input_tokens": total_in,
                    "total_output_tokens": total_out,
                    "estimated_cost_usd": round(est_cost, 6),
                    "runs": case_runs,
                }
            )

        report = {
            "generated_at": datetime.now(tz=UTC).isoformat(),
            "events_evaluated": [c[0] for c in cases],
            "backends": results,
        }

        def _write_report_sync() -> str:
            out_dir = Path(self.hass.config.config_dir) / "precip"
            if out_dir.is_symlink():
                return str(out_dir / "benchmark_report.json")
            out_dir.mkdir(parents=True, exist_ok=True)
            out_path = out_dir / "benchmark_report.json"
            _safe_write_bytes(out_path, json.dumps(report, indent=2).encode("utf-8"))
            return str(out_path)

        report_path = await self.hass.async_add_executor_job(_write_report_sync)

        # Post summary as a Home Assistant persistent notification (§10)
        if results:
            lines = [
                f"- **{r['model']}** (`{r['backend']}`): "
                f"agreement `{int(r['agreement_rate'] * 100)}%`, "
                f"avg `{r['avg_latency_ms'] or 'N/A'} ms`, "
                f"tokens `{r['total_input_tokens']} in / {r['total_output_tokens']} out`, "
                f"est. cost `${r['estimated_cost_usd']:.5f}`"
                for r in results
            ]
            summary_md = (
                f"Evaluated **{len(cases)}** storm event(s).\n\n"
                + "\n".join(lines)
                + f"\n\nSaved full JSON report to `{report_path}`."
            )
        else:
            summary_md = (
                "No AI backends are currently configured. Enable `ai_task` or a direct "
                f"AI provider in Precip options to benchmark. Report saved to `{report_path}`."
            )

        if self.hass.services.has_service("persistent_notification", "create"):
            await self.hass.services.async_call(
                "persistent_notification",
                "create",
                {
                    "title": "Precip AI Benchmark Results",
                    "message": summary_md,
                    "notification_id": "precip_ai_benchmark",
                },
                blocking=False,
            )

        return report
