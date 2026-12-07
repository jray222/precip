"""Deterministic FFT phase-correlation motion estimation and semi-Lagrangian ETA extrapolation."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import datetime, timedelta

import numpy as np

from .palette import dbz_to_intensity_class
from .units import format_speed

PRECIP_THRESHOLD_DBZ = 20.0
MOTION_ECHO_MIN_DBZ = 15.0
MIN_PRECIP_PIXEL_FRACTION = 0.01  # Mask out frames with < 1% precip pixels per spec §5
FORECAST_HORIZON_MIN = 120
FORECAST_STEP_MIN = 5


@dataclass
class TimelineSlot:
    """15-minute forecast slot for the UI timeline."""

    offset_min: int
    time_iso: str
    dbz: float
    intensity: str


@dataclass
class ProviderMotionResult:
    """Result of deterministic motion & advection analysis for one radar provider."""

    provider_key: str
    online: bool = True
    frame_count: int = 0
    last_frame_utc: datetime | None = None
    precip_in_watch: bool = False
    present_in_alert: bool = False
    at_home: bool = False
    eta_minutes: int | None = None
    duration_minutes: int | None = None
    end_minutes: int | None = None
    peak_dbz: float = 0.0
    mean_path_dbz: float = 0.0
    current_home_dbz: float = 0.0
    echo_coverage_fraction: float = 0.0
    speed_kmh: float = 0.0
    bearing_deg: float | None = None
    bearing_cardinal: str = "CALM"
    vx_kmh: float = 0.0  # Eastward (+x) velocity in km/h
    vy_kmh: float = 0.0  # Northward (-y in image rows) velocity in km/h
    trend: str = "steady"  # "intensifying" | "steady" | "weakening"
    timeline: list[TimelineSlot] = field(default_factory=list)
    extrapolated_grids: list[tuple[int, np.ndarray]] = field(default_factory=list)


def bearing_to_cardinal(bearing_deg: float | None) -> str:
    """Convert compass bearing (0=N, 90=E) to 8-point cardinal direction."""
    if bearing_deg is None:
        return "CALM"
    dirs = ("N", "NE", "E", "SE", "S", "SW", "W", "NW")
    idx = int(((bearing_deg % 360.0) + 22.5) // 45.0) % 8
    return dirs[idx]


def format_motion_text(
    bearing_deg: float | None,
    speed_kmh: float,
    unit_system: str = "metric",
) -> str:
    """Format motion vector as human-readable string, e.g. 'NE 40 km/h' or 'NE 25 mph'."""
    if bearing_deg is None or speed_kmh < 2.0:
        return "Stationary"
    card = bearing_to_cardinal(bearing_deg)
    return f"{card} {format_speed(speed_kmh, unit_system)}"


def _subpixel_parabolic_offset(c_minus: float, c_zero: float, c_plus: float) -> float:
    """1D parabolic peak refinement around integer FFT correlation maximum."""
    denom = 2.0 * (2.0 * c_zero - c_minus - c_plus)
    if abs(denom) < 1e-9:
        return 0.0
    delta = (c_plus - c_minus) / denom
    return max(-0.5, min(0.5, delta))


def phase_correlation_shift(
    prev_grid: np.ndarray,
    curr_grid: np.ndarray,
    window: np.ndarray | None = None,
) -> tuple[float, float, float]:
    """Compute (dx_px, dy_px, peak_quality) from prev_grid -> curr_grid via 2D FFT phase correlation.

    dx_px > 0 means echo moved right (East).
    dy_px > 0 means echo moved down (South).
    Uses pure numpy FFT with Hann windowing and sub-pixel peak refinement.
    """
    h, w = prev_grid.shape
    if window is None:
        wy = np.hanning(h).astype(np.float32)
        wx = np.hanning(w).astype(np.float32)
        window = np.outer(wy, wx)

    # Smooth continuous intensity field above echo threshold
    a = np.where(prev_grid >= MOTION_ECHO_MIN_DBZ, prev_grid, 0.0).astype(np.float32)
    b = np.where(curr_grid >= MOTION_ECHO_MIN_DBZ, curr_grid, 0.0).astype(np.float32)

    a_mean = float(np.mean(a))
    b_mean = float(np.mean(b))
    if a_mean < 1e-5 or b_mean < 1e-5:
        return 0.0, 0.0, 0.0

    aw = (a - a_mean) * window
    bw = (b - b_mean) * window

    fa = np.fft.rfft2(aw)
    fb = np.fft.rfft2(bw)
    cross = fb * np.conj(fa)
    denom = np.abs(cross)

    # Normalized cross-power spectrum with mild Wiener regularization against high-freq noise
    eps = float(np.percentile(denom, 75)) * 0.05 + 1e-8
    cps = cross / (denom + eps)
    corr = np.fft.irfft2(cps, s=(h, w))

    # Limit plausible shift to < 40% of domain per frame pair to prevent wrap-around aliasing
    corr_shifted = np.fft.fftshift(corr)
    cy, cx = h // 2, w // 2
    max_r = max(8, min(h, w) * 2 // 5)
    y0, y1 = max(1, cy - max_r), min(h - 1, cy + max_r)
    x0, x1 = max(1, cx - max_r), min(w - 1, cx + max_r)

    sub = corr_shifted[y0:y1, x0:x1]
    flat_idx = int(np.argmax(sub))
    local_y, local_x = divmod(flat_idx, sub.shape[1])
    peak_y = y0 + local_y
    peak_x = x0 + local_x
    peak_val = float(corr_shifted[peak_y, peak_x])

    if peak_val <= 0.0:
        return 0.0, 0.0, 0.0

    sub_x = _subpixel_parabolic_offset(
        float(corr_shifted[peak_y, peak_x - 1]),
        peak_val,
        float(corr_shifted[peak_y, peak_x + 1]),
    )
    sub_y = _subpixel_parabolic_offset(
        float(corr_shifted[peak_y - 1, peak_x]),
        peak_val,
        float(corr_shifted[peak_y + 1, peak_x]),
    )

    dx = (peak_x - cx) + sub_x
    dy = (peak_y - cy) + sub_y
    return float(dx), float(dy), peak_val


def advect_grid(grid: np.ndarray, dx_px: float, dy_px: float) -> np.ndarray:
    """Semi-Lagrangian forward advection of `grid` by `(dx_px, dy_px)` using bilinear sampling.

    Out-of-bounds upstream source pixels are padded with 0.0 dBZ (no periodic wrap-around).
    """
    if abs(dx_px) < 0.05 and abs(dy_px) < 0.05:
        return grid.copy()

    h, w = grid.shape
    ys = np.arange(h, dtype=np.float32) - float(dy_px)
    xs = np.arange(w, dtype=np.float32) - float(dx_px)

    valid_y = (ys >= 0.0) & (ys <= h - 1.001)
    valid_x = (xs >= 0.0) & (xs <= w - 1.001)

    ys_clamped = np.clip(ys, 0.0, h - 1.001)
    xs_clamped = np.clip(xs, 0.0, w - 1.001)

    y0 = np.floor(ys_clamped).astype(np.int32)
    x0 = np.floor(xs_clamped).astype(np.int32)
    y1 = np.minimum(y0 + 1, h - 1)
    x1 = np.minimum(x0 + 1, w - 1)

    wy = (ys_clamped - y0)[:, None]
    wx = (xs_clamped - x0)[None, :]

    top = grid[y0[:, None], x0[None, :]] * (1.0 - wx) + grid[y0[:, None], x1[None, :]] * wx
    bot = grid[y1[:, None], x0[None, :]] * (1.0 - wx) + grid[y1[:, None], x1[None, :]] * wx
    out = top * (1.0 - wy) + bot * wy

    mask = valid_y[:, None] & valid_x[None, :]
    out = np.where(mask, out, 0.0).astype(np.float32)
    return out


def _circular_mask(shape: tuple[int, int], radius_px: float) -> np.ndarray:
    h, w = shape
    cy = (h - 1) / 2.0
    cx = (w - 1) / 2.0
    yy, xx = np.ogrid[:h, :w]
    dist_sq = (yy - cy) ** 2 + (xx - cx) ** 2
    return dist_sq <= (radius_px**2)


def _effective_zone_dbz(grid: np.ndarray, mask: np.ndarray) -> float:
    """Compute representative dBZ inside a circular zone (90th percentile of active echoes)."""
    vals = grid[mask]
    if vals.size == 0:
        return 0.0
    active = vals[vals >= PRECIP_THRESHOLD_DBZ]
    # Require at least a couple of pixels or 3% of the zone to reject isolated single-pixel AP clutter
    min_pixels = max(2, int(vals.size * 0.03))
    if active.size < min_pixels:
        return 0.0
    return float(np.percentile(active, 90))


def analyze_provider_frames(
    provider_key: str,
    frames: list[tuple[datetime, np.ndarray]],
    watch_radius_km: float,
    alert_radius_km: float,
    now_utc: datetime | None = None,
) -> ProviderMotionResult:
    """Run deterministic motion & ETA analysis on 1..N ordered (timestamp_utc, dbz_grid) frames."""
    if not frames:
        return ProviderMotionResult(provider_key=provider_key, online=False, frame_count=0)

    ordered = sorted(frames, key=lambda item: item[0])[-6:]
    last_ts, newest_grid = ordered[-1]
    ref_time = now_utc or last_ts
    h, w = newest_grid.shape
    km_per_px = (2.0 * watch_radius_km) / float(w)

    # Check precip coverage in watch radius
    watch_mask = _circular_mask((h, w), radius_px=w / 2.0)
    watch_pixels = newest_grid[watch_mask]
    active_watch = watch_pixels >= PRECIP_THRESHOLD_DBZ
    coverage_fraction = (
        float(np.count_nonzero(active_watch)) / float(max(1, watch_pixels.size))
    )
    precip_in_watch = coverage_fraction >= 0.002 or float(np.max(watch_pixels, initial=0.0)) >= 25.0

    # Pairwise FFT phase correlation across frames with >= 1% echo pixels
    wy = np.hanning(h).astype(np.float32)
    wx = np.hanning(w).astype(np.float32)
    window = np.outer(wy, wx)

    vx_samples: list[float] = []
    vy_samples: list[float] = []

    for idx in range(1, len(ordered)):
        t_prev, g_prev = ordered[idx - 1]
        t_curr, g_curr = ordered[idx]
        dt_hours = (t_curr - t_prev).total_seconds() / 3600.0
        if dt_hours <= 1.0 / 120.0 or dt_hours > 2.0:
            continue

        frac_prev = float(np.count_nonzero(g_prev >= MOTION_ECHO_MIN_DBZ)) / float(h * w)
        frac_curr = float(np.count_nonzero(g_curr >= MOTION_ECHO_MIN_DBZ)) / float(h * w)
        if frac_prev < MIN_PRECIP_PIXEL_FRACTION or frac_curr < MIN_PRECIP_PIXEL_FRACTION:
            continue

        dx_px, dy_px, quality = phase_correlation_shift(g_prev, g_curr, window=window)
        if quality <= 0.01:
            continue

        vx_kmh_pair = (dx_px * km_per_px) / dt_hours
        # Image +y is South, so Northward velocity vy_kmh = -(dy_px * km_per_px) / dt_hours
        vy_kmh_pair = -(dy_px * km_per_px) / dt_hours
        speed_pair = math.hypot(vx_kmh_pair, vy_kmh_pair)
        if speed_pair <= 160.0:  # Reject physically implausible radar jumps (>160 km/h)
            vx_samples.append(vx_kmh_pair)
            vy_samples.append(vy_kmh_pair)

    if vx_samples:
        vx_kmh = float(np.median(vx_samples))
        vy_kmh = float(np.median(vy_samples))
    else:
        vx_kmh = 0.0
        vy_kmh = 0.0

    speed_kmh = math.hypot(vx_kmh, vy_kmh)
    if speed_kmh >= 2.0:
        # Compass bearing in degrees [0, 360) of direction storm is MOVING TOWARD:
        #vx>0, vy=0 -> 90 (E); vx=0, vy>0 -> 0 (N)
        bearing_deg: float | None = (math.degrees(math.atan2(vx_kmh, vy_kmh)) + 360.0) % 360.0
    else:
        bearing_deg = None

    # Intensity trend: echo_area * mean_dbz across valid frames
    mass_series: list[float] = []
    for _, g in ordered:
        echo = g[g >= PRECIP_THRESHOLD_DBZ]
        if echo.size > 0:
            mass_series.append(float(echo.size) * float(np.mean(echo)))
        else:
            mass_series.append(0.0)

    trend = "steady"
    if len(mass_series) >= 2 and max(mass_series) > 0.0:
        early = float(np.mean(mass_series[: max(1, len(mass_series) // 2)]))
        late = float(np.mean(mass_series[len(mass_series) // 2 :]))
        base = max(early, 1.0)
        rel_change = (late - early) / base
        if rel_change >= 0.15:
            trend = "intensifying"
        elif rel_change <= -0.15:
            trend = "weakening"

    # Zones around home:
    # - home_mask: immediate overhead neighborhood (~8 km, capped by alert_radius) for "RAINING now"
    # - alert_mask: alert corridor (default 25 km) for approaching threat & glanced storms
    home_radius_km = min(max(5.0, alert_radius_km * 0.35), alert_radius_km)
    home_mask = _circular_mask((h, w), radius_px=max(2.0, home_radius_km / km_per_px))
    alert_mask = _circular_mask((h, w), radius_px=max(3.0, alert_radius_km / km_per_px))

    # Account for age of newest radar frame relative to ref_time
    frame_lag_min = max(0.0, min(30.0, (ref_time - last_ts).total_seconds() / 60.0))

    # Extrapolate every 5 minutes from 0..120 min relative to ref_time
    px_per_min_x = (vx_kmh / 60.0) / km_per_px
    px_per_min_y = (-vy_kmh / 60.0) / km_per_px

    step_offsets = list(range(0, FORECAST_HORIZON_MIN + 1, FORECAST_STEP_MIN))
    home_dbz_by_step: list[tuple[int, float]] = []
    alert_dbz_by_step: list[tuple[int, float]] = []
    timeline: list[TimelineSlot] = []
    extrapolated_grids: list[tuple[int, np.ndarray]] = []

    for offset_min in step_offsets:
        total_advect_min = frame_lag_min + float(offset_min)
        adv = advect_grid(
            newest_grid,
            dx_px=px_per_min_x * total_advect_min,
            dy_px=px_per_min_y * total_advect_min,
        )
        h_dbz = _effective_zone_dbz(adv, home_mask)
        a_dbz = _effective_zone_dbz(adv, alert_mask)
        home_dbz_by_step.append((offset_min, h_dbz))
        alert_dbz_by_step.append((offset_min, a_dbz))

        if offset_min % 15 == 0:
            slot_dbz = max(h_dbz, a_dbz * 0.9)
            slot_time = (ref_time + timedelta(minutes=offset_min)).isoformat()
            timeline.append(
                TimelineSlot(
                    offset_min=offset_min,
                    time_iso=slot_time,
                    dbz=round(slot_dbz, 1),
                    intensity=dbz_to_intensity_class(slot_dbz),
                )
            )
            if offset_min in (15, 30, 45, 60):
                extrapolated_grids.append((offset_min, adv))

    current_home_dbz = home_dbz_by_step[0][1]
    at_home = current_home_dbz >= PRECIP_THRESHOLD_DBZ

    # Choose primary track series: direct home hit if any step hits home_mask, else alert corridor
    direct_hits = [t for t, d in home_dbz_by_step if d >= PRECIP_THRESHOLD_DBZ]
    alert_hits = [t for t, d in alert_dbz_by_step if d >= PRECIP_THRESHOLD_DBZ]

    active_series = home_dbz_by_step if direct_hits else alert_dbz_by_step
    hit_offsets = direct_hits if direct_hits else alert_hits

    eta_minutes: int | None = None
    duration_minutes: int | None = None
    end_minutes: int | None = None
    peak_dbz = 0.0
    mean_path_dbz = 0.0
    present_in_alert = bool(hit_offsets)

    if hit_offsets:
        eta_minutes = 0 if at_home else hit_offsets[0]
        # Contiguous precip window allowing brief 10-min gap inside cellular storms
        start_t = eta_minutes
        last_wet_t = start_t
        wet_dbzs: list[float] = []
        started = False
        for t, d in active_series:
            if t < start_t:
                continue
            if d >= PRECIP_THRESHOLD_DBZ:
                started = True
                last_wet_t = t
                wet_dbzs.append(d)
            elif started and (t - last_wet_t) > 15:
                break

        end_minutes = last_wet_t + FORECAST_STEP_MIN
        duration_minutes = max(FORECAST_STEP_MIN, end_minutes - start_t)
        peak_dbz = float(max(wet_dbzs)) if wet_dbzs else 0.0
        mean_path_dbz = float(np.mean(wet_dbzs)) if wet_dbzs else 0.0
    elif precip_in_watch:
        # Precip exists inside watch radius even though projected linear path misses alert zone
        peak_dbz = float(np.percentile(watch_pixels[active_watch], 95)) if np.any(active_watch) else 0.0
        mean_path_dbz = float(np.mean(watch_pixels[active_watch])) if np.any(active_watch) else 0.0

    return ProviderMotionResult(
        provider_key=provider_key,
        online=True,
        frame_count=len(ordered),
        last_frame_utc=last_ts,
        precip_in_watch=precip_in_watch,
        present_in_alert=present_in_alert,
        at_home=at_home,
        eta_minutes=eta_minutes,
        duration_minutes=duration_minutes,
        end_minutes=end_minutes,
        peak_dbz=round(peak_dbz, 1),
        mean_path_dbz=round(mean_path_dbz, 1),
        current_home_dbz=round(current_home_dbz, 1),
        echo_coverage_fraction=round(coverage_fraction, 4),
        speed_kmh=round(speed_kmh, 1),
        bearing_deg=round(bearing_deg, 1) if bearing_deg is not None else None,
        bearing_cardinal=bearing_to_cardinal(bearing_deg),
        vx_kmh=round(vx_kmh, 1),
        vy_kmh=round(vy_kmh, 1),
        trend=trend,
        timeline=timeline,
        extrapolated_grids=extrapolated_grids,
    )
