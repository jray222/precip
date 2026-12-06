"""Tests for radar color palettes, FFT phase correlation motion, and ETA extrapolation."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

from custom_components.precip.analysis.consensus import angular_diff_deg
from custom_components.precip.analysis.motion import analyze_provider_frames
from custom_components.precip.analysis.palette import (
    dbz_to_intensity_class,
    rgba_to_dbz,
)
from custom_components.precip.const import (
    PROVIDER_IEM_NEXRAD,
    PROVIDER_NOAA_MRMS,
    PROVIDER_OPENWEATHERMAP,
    PROVIDER_RAINVIEWER,
)

FIXTURES_DIR = Path(__file__).parent / "fixtures"


def _gaussian_storm(
    size: int,
    cx: float,
    cy: float,
    sigma: float = 16.0,
    peak_dbz: float = 48.0,
) -> np.ndarray:
    yy, xx = np.ogrid[:size, :size]
    dist_sq = (xx - cx) ** 2 + (yy - cy) ** 2
    grid = peak_dbz * np.exp(-dist_sq / (2.0 * sigma**2))
    return np.where(grid >= 15.0, grid, 0.0).astype(np.float32)


def test_palette_lookup_tables_against_fixtures() -> None:
    """Verify each provider color lookup table and alpha=0 handling against PNG fixtures."""
    clear_rgba = np.array(Image.open(FIXTURES_DIR / "clear.png").convert("RGBA"))
    assert float(np.max(rgba_to_dbz(clear_rgba, PROVIDER_RAINVIEWER))) == 0.0

    # RainViewer Universal Blue #ffc500ff == 38.0 dBZ
    rv_rgba = np.array(Image.open(FIXTURES_DIR / "approaching.png").convert("RGBA"))
    rv_dbz = rgba_to_dbz(rv_rgba, PROVIDER_RAINVIEWER)
    assert float(np.max(rv_dbz)) == pytest.approx(38.0, abs=1.0)
    assert float(rv_dbz[0, 0]) == 0.0  # transparent corner ignored

    # IEM / NOAA MRMS n0q (255, 226, 0, 255) == 40.0 dBZ
    iem_rgba = np.array(Image.open(FIXTURES_DIR / "stationary.png").convert("RGBA"))
    assert float(np.max(rgba_to_dbz(iem_rgba, PROVIDER_IEM_NEXRAD))) == pytest.approx(
        40.0, abs=0.5
    )
    assert float(np.max(rgba_to_dbz(iem_rgba, PROVIDER_NOAA_MRMS))) == pytest.approx(
        40.0, abs=0.5
    )

    # OpenWeatherMap custom stop (255, 0, 0, 255) == ~42.3 dBZ
    owm_img = np.zeros((32, 32, 4), dtype=np.uint8)
    owm_img[8:24, 8:24] = (255, 0, 0, 255)
    owm_dbz = rgba_to_dbz(owm_img, PROVIDER_OPENWEATHERMAP)
    assert float(np.max(owm_dbz)) == pytest.approx(42.3, abs=1.0)

    assert dbz_to_intensity_class(12.0) == "none"
    assert dbz_to_intensity_class(25.0) == "light"
    assert dbz_to_intensity_class(40.0) == "moderate"
    assert dbz_to_intensity_class(50.0) == "heavy"
    assert dbz_to_intensity_class(58.0) == "severe"


@pytest.mark.parametrize(
    ("true_bearing_deg", "true_speed_kmh"),
    [
        (45.0, 48.0),   # NE storm
        (90.0, 60.0),   # Eastward squall line
        (135.0, 40.0),  # SE clipper
        (225.0, 36.0),  # SW motion
    ],
)
def test_motion_bearing_and_speed_accuracy(
    true_bearing_deg: float, true_speed_kmh: float
) -> None:
    """Synthetic shifted blobs must recover bearing within ±10° and speed within ±15% (§12)."""
    grid_size = 256
    watch_km = 80.0
    km_per_px = (2.0 * watch_km) / grid_size  # 0.625 km/px
    dt_min = 5

    rad = np.deg2rad(true_bearing_deg)
    vx_kmh = true_speed_kmh * np.sin(rad)
    vy_kmh = true_speed_kmh * np.cos(rad)
    dx_per_step = (vx_kmh * (dt_min / 60.0)) / km_per_px
    dy_per_step = -(vy_kmh * (dt_min / 60.0)) / km_per_px

    t0 = datetime(2026, 12, 6, 12, 0, tzinfo=UTC)
    frames: list[tuple[datetime, np.ndarray]] = []
    start_cx = 128.0 - 3.0 * dx_per_step
    start_cy = 128.0 - 3.0 * dy_per_step

    for i in range(6):
        ts = t0 + timedelta(minutes=i * dt_min)
        grid = _gaussian_storm(
            grid_size,
            cx=start_cx + i * dx_per_step,
            cy=start_cy + i * dy_per_step,
            sigma=18.0,
            peak_dbz=46.0,
        )
        frames.append((ts, grid))

    res = analyze_provider_frames(
        PROVIDER_IEM_NEXRAD,
        frames,
        watch_radius_km=watch_km,
        alert_radius_km=25.0,
        now_utc=frames[-1][0],
    )

    assert res.bearing_deg is not None
    assert angular_diff_deg(res.bearing_deg, true_bearing_deg) <= 10.0
    assert res.speed_kmh == pytest.approx(true_speed_kmh, rel=0.15)


def test_approaching_eta_and_intensifying_trend() -> None:
    """Storm 30 km SW moving NE at 60 km/h yields ETA ~30 min and intensifying trend."""
    grid_size = 256
    watch_km = 80.0
    km_per_px = (2.0 * watch_km) / grid_size
    t_now = datetime(2026, 12, 6, 12, 30, tzinfo=UTC)

    # At t_now, storm center is 35 km SW of home (128, 128), moving NE (45 deg) at 60 km/h
    # 35 km SW -> dx_km = -24.75, dy_km = -24.75 (South -> +y in image)
    now_cx = 128.0 - (24.75 / km_per_px)
    now_cy = 128.0 + (24.75 / km_per_px)

    vx = 60.0 * np.sin(np.deg2rad(45.0))
    vy = 60.0 * np.cos(np.deg2rad(45.0))
    dx_5m = (vx * (5.0 / 60.0)) / km_per_px
    dy_5m = -(vy * (5.0 / 60.0)) / km_per_px

    frames: list[tuple[datetime, np.ndarray]] = []
    for step_back in range(4, -1, -1):
        ts = t_now - timedelta(minutes=step_back * 5)
        peak = 48.0 - step_back * 3.5  # growing from 34 -> 48 dBZ
        g = _gaussian_storm(
            grid_size,
            cx=now_cx - step_back * dx_5m,
            cy=now_cy - step_back * dy_5m,
            sigma=14.0,
            peak_dbz=peak,
        )
        frames.append((ts, g))

    res = analyze_provider_frames(
        PROVIDER_RAINVIEWER,
        frames,
        watch_radius_km=watch_km,
        alert_radius_km=25.0,
        now_utc=t_now,
    )

    assert res.precip_in_watch is True
    assert res.at_home is False
    assert res.present_in_alert is True
    assert res.eta_minutes is not None
    assert 15 <= res.eta_minutes <= 35
    assert res.trend == "intensifying"
