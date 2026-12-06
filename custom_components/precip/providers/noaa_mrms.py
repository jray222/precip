"""NOAA Multi-Radar Multi-Sensor (MRMS) provider via NWS OpenGeo WMS."""

from __future__ import annotations

import asyncio
import io
import time
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from urllib.parse import urlencode

import numpy as np
from PIL import Image

from ..analysis.palette import rgba_to_dbz
from ..analysis.tiles import BBox
from ..const import ANALYSIS_GRID_SIZE, PROVIDER_NOAA_MRMS
from .base import RadarFrame, RadarProvider

MRMS_WMS_URL = "https://opengeo.ncep.noaa.gov/geoserver/conus/conus_bref_qcd/ows"
MRMS_LAYER = "conus_bref_qcd"
CAPABILITIES_TTL_SEC = 300.0


def _decode_wms_png_sync(raw_png: bytes, grid_size: int = ANALYSIS_GRID_SIZE) -> np.ndarray:
    """Decode WMS PNG bytes and map colors to dBZ."""
    img = Image.open(io.BytesIO(raw_png)).convert("RGBA")
    if img.size != (grid_size, grid_size):
        img = img.resize((grid_size, grid_size), Image.Resampling.NEAREST)
    return rgba_to_dbz(np.array(img, dtype=np.uint8), PROVIDER_NOAA_MRMS)


def _parse_capabilities_times(xml_text: str) -> list[str]:
    """Safely extract ISO-8601 time values from WMS GetCapabilities XML."""
    # Reject any XML containing DTD / ENTITY declarations (defense-in-depth against XXE/billion-laughs)
    upper_head = xml_text[:4096].upper()
    if "<!DOCTYPE" in upper_head or "<!ENTITY" in upper_head:
        return []
    root = ET.fromstring(xml_text)
    for elem in root.iter():
        if elem.tag.endswith("Dimension") and elem.attrib.get("name") == "time":
            raw = (elem.text or "").strip()
            if not raw:
                return []
            return [item.strip() for item in raw.split(",") if item.strip()]
    return []


def _parse_iso_utc(ts_str: str) -> datetime | None:
    """Parse ISO-8601 timestamp string to UTC datetime."""
    try:
        cleaned = ts_str.replace("Z", "+00:00")
        dt = datetime.fromisoformat(cleaned)
        return dt.astimezone(UTC)
    except ValueError:
        return None


class NoaaMrmsProvider(RadarProvider):
    """US independent radar reflectivity via NOAA/NCEP MRMS OpenGeo WMS."""

    key = PROVIDER_NOAA_MRMS
    name = "NOAA MRMS (US)"
    coverage = "us"
    requires_api_key = False

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._caps_cache: tuple[float, list[str]] | None = None

    async def _get_available_times(self) -> list[str]:
        now = time.monotonic()
        if self._caps_cache is not None and now < self._caps_cache[0]:
            return self._caps_cache[1]

        caps_url = f"{MRMS_WMS_URL}?service=WMS&version=1.3.0&request=GetCapabilities"
        raw_bytes = await self._fetch_bytes(caps_url, timeout_sec=15.0)
        xml_text = raw_bytes.decode("utf-8", errors="ignore")
        times = await self._run_in_executor(_parse_capabilities_times, xml_text)
        self._caps_cache = (now + CAPABILITIES_TTL_SEC, times)
        return times

    async def async_get_frames(
        self,
        bbox: BBox,
        zoom: int,
        count: int = 6,
    ) -> list[RadarFrame]:
        """Fetch recent ~6-minute-spaced MRMS base reflectivity WMS frames."""
        all_times = await self._get_available_times()
        if all_times:
            # MRMS publishes every ~2 minutes; stride by 3 (~6 min) for clearer motion signal
            recent = all_times[-min(len(all_times), count * 3) :]
            selected_times = recent[::3][-count:]
            if all_times[-1] not in selected_times:
                selected_times = (selected_times + [all_times[-1]])[-count:]
        else:
            selected_times = [""]

        # WMS 1.3.0 with EPSG:4326 uses (lat_min, lon_min, lat_max, lon_max) axis order
        bbox_param = (
            f"{bbox.lat_min:.5f},{bbox.lon_min:.5f},"
            f"{bbox.lat_max:.5f},{bbox.lon_max:.5f}"
        )

        async def _build_one(time_iso: str) -> RadarFrame | None:
            params: dict[str, str] = {
                "service": "WMS",
                "version": "1.3.0",
                "request": "GetMap",
                "layers": MRMS_LAYER,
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

            url = f"{MRMS_WMS_URL}?{urlencode(params)}"
            ts_key = time_iso or datetime.now(tz=UTC).strftime("%Y%m%d%H%M")
            try:
                raw_png = await self._fetch_cached_tile(url, zoom, 0, 0, ts_key)
                dbz_grid = await self._run_in_executor(_decode_wms_png_sync, raw_png)
            except Exception:
                return None

            parsed_dt = _parse_iso_utc(time_iso) if time_iso else None
            return RadarFrame(
                timestamp=parsed_dt or datetime.now(tz=UTC),
                intensity_grid=dbz_grid,
                source_key=self.key,
                raw_png_bytes=raw_png,
            )

        built = await asyncio.gather(*(_build_one(t) for t in selected_times))
        return [f for f in built if f is not None]
