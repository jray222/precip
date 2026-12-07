"""NOAA nowCOAST Lightning Strike Density provider (NLDN / GLD360 WMS)."""

from __future__ import annotations

import asyncio
import io
import math
import time
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from typing import Any
from urllib.parse import urlencode

import aiohttp
import numpy as np
from PIL import Image

from ..analysis.lightning import LightningCell, LightningObservation
from ..analysis.motion import bearing_to_cardinal
from ..analysis.tiles import BBox
from ..const import ANALYSIS_GRID_SIZE, PROVIDER_NOAA_LIGHTNING, USER_AGENT

NOWCOAST_LIGHTNING_WMS_URL = (
    "https://nowcoast.noaa.gov/geoserver/observations/lightning_detection/wms"
)
NOWCOAST_LIGHTNING_LAYER = "ldn_lightning_strike_density"
CAPABILITIES_TTL_SEC = 300.0
# Native resolution of ldn_lightning_strike_density is ~8 km cells.
# Group detected pixels into ~8 km spatial buckets so strike counts reflect distinct strike cells.
CELL_BUCKET_KM = 8.0


def _parse_capabilities_times(xml_text: str) -> list[str]:
    """Safely extract ISO-8601 time values from WMS GetCapabilities XML."""
    upper_head = xml_text[:4096].upper()
    if "<!DOCTYPE" in upper_head or "<!ENTITY" in upper_head:
        return []
    try:
        root = ET.fromstring(xml_text)
    except ET.ParseError:
        return []
    for elem in root.iter():
        if elem.tag.endswith("Dimension") and elem.attrib.get("name") == "time":
            raw = (elem.text or "").strip()
            if not raw:
                return []
            return [item.strip() for item in raw.split(",") if item.strip()]
    return []


def _parse_iso_utc(ts_str: str) -> datetime | None:
    try:
        cleaned = ts_str.replace("Z", "+00:00")
        dt = datetime.fromisoformat(cleaned)
        return dt.astimezone(UTC)
    except ValueError:
        return None


def _pixel_intensity(r: int, g: int, b: int) -> float:
    """Map nowCOAST yellow->orange->red->magenta strike density palette to 0.2..1.0."""
    # Pale yellow (255, 255, 204) -> low (~0.25)
    # Bright yellow (255, 255, 0) -> moderate-low (~0.45)
    # Orange (255, 164, 0) -> moderate (~0.68)
    # Deep orange/red (255, 69, 0) -> high (~0.88)
    # Dark red/magenta -> extreme (~1.0)
    if r >= 200 and g >= 240 and b >= 140:
        return 0.25
    if r >= 200 and g >= 220:
        return 0.45
    if r >= 200 and g >= 130:
        return 0.68
    if r >= 180 and g >= 50:
        return 0.85
    return 1.0


def extract_lightning_cells_from_rgba(
    rgba: np.ndarray,
    watch_radius_km: float,
    alert_radius_km: float,
) -> tuple[list[LightningCell], int, int]:
    """Extract discrete ~8 km lightning strike cells within watch_radius_km from an RGBA grid.

    Returns (cells_sorted_by_distance, strikes_in_watch, strikes_in_alert).
    """
    if rgba.ndim != 3 or rgba.shape[2] < 4:
        return [], 0, 0

    h, w, _ = rgba.shape
    alpha = rgba[:, :, 3]
    ys, xs = np.nonzero(alpha > 20)
    if ys.size == 0:
        return [], 0, 0

    cy = (h - 1) / 2.0
    cx = (w - 1) / 2.0
    km_per_px = (2.0 * watch_radius_km) / float(max(1, w))
    bucket_px = max(2.0, CELL_BUCKET_KM / max(0.1, km_per_px))

    # Bucket active pixels into ~8 km spatial cells, keeping the highest-intensity/closest pixel per bucket
    buckets: dict[tuple[int, int], tuple[float, float, float, float, float]] = {}
    for py, px in zip(ys.tolist(), xs.tolist(), strict=False):
        dx_km = (px - cx) * km_per_px
        dy_km = (cy - py) * km_per_px  # Northward (+y in km is upward in image)
        dist_km = math.hypot(dx_km, dy_km)
        if dist_km > watch_radius_km:
            continue

        r = int(rgba[py, px, 0])
        g = int(rgba[py, px, 1])
        b = int(rgba[py, px, 2])
        inten = _pixel_intensity(r, g, b)

        bkey = (int(px // bucket_px), int(py // bucket_px))
        prev = buckets.get(bkey)
        if prev is None or inten > prev[3] or (inten == prev[3] and dist_km < prev[2]):
            bearing = (math.degrees(math.atan2(dx_km, dy_km)) + 360.0) % 360.0
            buckets[bkey] = (
                px / float(max(1, w - 1)),
                py / float(max(1, h - 1)),
                dist_km,
                inten,
                bearing,
            )

    cells: list[LightningCell] = []
    in_alert = 0
    for x_frac, y_frac, dist_km, inten, bearing in buckets.values():
        if dist_km <= alert_radius_km:
            in_alert += 1
        cells.append(
            LightningCell(
                x_frac=round(x_frac, 4),
                y_frac=round(y_frac, 4),
                distance_km=round(dist_km, 1),
                bearing_deg=round(bearing, 1),
                bearing_cardinal=bearing_to_cardinal(bearing),
                intensity=round(inten, 2),
            )
        )

    cells.sort(key=lambda c: c.distance_km)
    return cells, len(cells), in_alert


def decode_lightning_png_sync(
    raw_png: bytes,
    watch_radius_km: float,
    alert_radius_km: float,
    grid_size: int = ANALYSIS_GRID_SIZE,
) -> tuple[list[LightningCell], int, int]:
    """Decode WMS PNG bytes and extract lightning strike cells."""
    img = Image.open(io.BytesIO(raw_png)).convert("RGBA")
    if img.size != (grid_size, grid_size):
        img = img.resize((grid_size, grid_size), Image.Resampling.NEAREST)
    rgba = np.array(img, dtype=np.uint8)
    return extract_lightning_cells_from_rgba(rgba, watch_radius_km, alert_radius_km)


class NoaaLightningProvider:
    """Fetches recent 15-min lightning strike density maps from NOAA nowCOAST WMS."""

    key = PROVIDER_NOAA_LIGHTNING
    name = "NOAA Lightning (Americas)"

    def __init__(
        self,
        session: aiohttp.ClientSession,
        executor_runner: Any,
    ) -> None:
        self._session = session
        self._run_in_executor = executor_runner
        self._caps_cache: tuple[float, list[str]] | None = None

    async def _fetch_bytes(
        self, url: str, timeout_sec: float = 15.0, max_bytes: int = 8 * 1024 * 1024
    ) -> bytes:
        timeout = aiohttp.ClientTimeout(total=timeout_sec)
        try:
            async with self._session.get(
                url,
                headers={"User-Agent": USER_AGENT},
                timeout=timeout,
                allow_redirects=False,
            ) as resp:
                if resp.status >= 400:
                    raise RuntimeError(f"NOAA Lightning HTTP {resp.status}")
                chunks: list[bytes] = []
                total = 0
                async for chunk in resp.content.iter_chunked(65536):
                    total += len(chunk)
                    if total > max_bytes:
                        raise ValueError(
                            f"NOAA Lightning response exceeded {max_bytes} bytes"
                        )
                    chunks.append(chunk)
                return b"".join(chunks)
        except aiohttp.ClientError as err:
            raise RuntimeError(
                f"NOAA Lightning network error ({type(err).__name__})"
            ) from None

    async def _get_available_times(self) -> list[str]:
        now = time.monotonic()
        if self._caps_cache is not None and now < self._caps_cache[0]:
            return self._caps_cache[1]
        caps_url = (
            f"{NOWCOAST_LIGHTNING_WMS_URL}"
            "?service=WMS&version=1.3.0&request=GetCapabilities"
        )
        raw = await self._fetch_bytes(caps_url, timeout_sec=12.0)
        xml_text = raw.decode("utf-8", errors="ignore")
        times = await self._run_in_executor(_parse_capabilities_times, xml_text)
        self._caps_cache = (now + CAPABILITIES_TTL_SEC, times)
        return times

    async def _fetch_frame_cells(
        self,
        bbox: BBox,
        time_iso: str,
        watch_radius_km: float,
        alert_radius_km: float,
    ) -> tuple[list[LightningCell], int, int]:
        bbox_param = (
            f"{bbox.lat_min:.5f},{bbox.lon_min:.5f},"
            f"{bbox.lat_max:.5f},{bbox.lon_max:.5f}"
        )
        params: dict[str, str] = {
            "service": "WMS",
            "version": "1.3.0",
            "request": "GetMap",
            "layers": NOWCOAST_LIGHTNING_LAYER,
            "styles": "",
            "crs": "EPSG:4326",
            "bbox": bbox_param,
            "width": str(ANALYSIS_GRID_SIZE),
            "height": str(ANALYSIS_GRID_SIZE),
            "format": "image/png",
            "transparent": "true",
        }
        if time_iso:
            params["time"] = time_iso
        url = f"{NOWCOAST_LIGHTNING_WMS_URL}?{urlencode(params)}"
        raw_png = await self._fetch_bytes(url, timeout_sec=15.0)
        return await self._run_in_executor(
            decode_lightning_png_sync,
            raw_png,
            watch_radius_km,
            alert_radius_km,
        )

    async def async_get_observation(
        self,
        bbox: BBox,
        watch_radius_km: float,
        alert_radius_km: float,
        now_utc: datetime | None = None,
    ) -> LightningObservation:
        """Fetch latest (and previous 15-min) lightning strike density frames."""
        ref_utc = now_utc or datetime.now(tz=UTC)
        try:
            times = await self._get_available_times()
        except Exception:
            times = []

        latest_time = times[-1] if times else ""
        prev_time = times[-2] if len(times) >= 2 else ""

        latest_task = self._fetch_frame_cells(
            bbox, latest_time, watch_radius_km, alert_radius_km
        )
        if prev_time:
            prev_task = self._fetch_frame_cells(
                bbox, prev_time, watch_radius_km, alert_radius_km
            )
            results = await asyncio.gather(
                latest_task, prev_task, return_exceptions=True
            )
            if isinstance(results[0], Exception):
                raise results[0]
            cells, in_watch, in_alert = results[0]
            prev_watch = (
                results[1][1] if not isinstance(results[1], Exception) else None
            )
        else:
            cells, in_watch, in_alert = await latest_task
            prev_watch = None

        frame_dt = (_parse_iso_utc(latest_time) if latest_time else None) or ref_utc
        closest = cells[0] if cells else None

        if in_watch == 0:
            trend = "none"
        elif prev_watch is None:
            trend = "steady"
        elif in_watch >= prev_watch + 2 or (prev_watch == 0 and in_watch > 0):
            trend = "increasing"
        elif in_watch <= prev_watch - 2:
            trend = "decreasing"
        else:
            trend = "steady"

        return LightningObservation(
            online=True,
            strikes_in_watch=in_watch,
            strikes_in_alert=in_alert,
            closest_km=closest.distance_km if closest else None,
            closest_bearing_deg=closest.bearing_deg if closest else None,
            closest_bearing_cardinal=closest.bearing_cardinal if closest else None,
            trend=trend,
            last_strike_utc=frame_dt if in_watch > 0 else None,
            frame_utc=frame_dt,
            cells=cells[:30],
        )
