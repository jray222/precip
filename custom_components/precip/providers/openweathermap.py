"""OpenWeatherMap precipitation_new radar tile provider."""

from __future__ import annotations

import asyncio
from collections import deque
from datetime import UTC, datetime
from urllib.parse import urlencode

from ..analysis.palette import OWM_CUSTOM_PALETTE_QUERY
from ..analysis.tiles import BBox, tiles_for_bbox
from ..const import PROVIDER_OPENWEATHERMAP
from .base import RadarFrame, RadarProvider, decode_stitched_frame_sync

OWM_TILE_BASE = "https://tile.openweathermap.org/map/precipitation_new"


class OpenWeatherMapProvider(RadarProvider):
    """Global precipitation map tiles from OpenWeatherMap (optional third opinion)."""

    key = PROVIDER_OPENWEATHERMAP
    name = "OpenWeatherMap"
    coverage = "global"
    requires_api_key = True
    max_zoom = 8

    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self._rolling_frames: deque[RadarFrame] = deque(maxlen=6)

    async def async_get_frames(
        self,
        bbox: BBox,
        zoom: int,
        count: int = 6,
    ) -> list[RadarFrame]:
        """Fetch current OWM precipitation tiles and maintain rolling multi-frame buffer."""
        if not self._api_key:
            return []

        z = max(5, min(self.max_zoom, zoom))
        tile_coords, _ = tiles_for_bbox(bbox, z)
        now_utc = datetime.now(tz=UTC)
        slot_minute = (now_utc.minute // 10) * 10
        slot_dt = now_utc.replace(minute=slot_minute, second=0, microsecond=0)
        ts_key = slot_dt.strftime("%Y%m%d%H%M")

        query = urlencode(
            {
                "appid": self._api_key,
                "palette": OWM_CUSTOM_PALETTE_QUERY,
                "fill_bound": "true",
            }
        )

        async def _get_one(tx: int, ty: int) -> tuple[tuple[int, int], bytes | None]:
            url = f"{OWM_TILE_BASE}/{z}/{tx}/{ty}.png?{query}"
            try:
                raw = await self._fetch_cached_tile(url, z, tx, ty, ts_key)
                return (tx, ty), raw
            except Exception:
                return (tx, ty), None

        tile_results = await asyncio.gather(
            *(_get_one(tx, ty) for tx, ty in tile_coords)
        )
        tile_map = {coord: raw for coord, raw in tile_results if raw is not None}
        if not tile_map:
            return list(self._rolling_frames)[-count:]

        dbz_grid, png_bytes = await self._run_in_executor(
            decode_stitched_frame_sync,
            tile_map,
            bbox,
            z,
            self.key,
        )
        latest = RadarFrame(
            timestamp=slot_dt,
            intensity_grid=dbz_grid,
            source_key=self.key,
            raw_png_bytes=png_bytes,
        )

        # Update rolling history deduplicated by 10-minute slot
        if self._rolling_frames and self._rolling_frames[-1].timestamp == slot_dt:
            self._rolling_frames[-1] = latest
        else:
            self._rolling_frames.append(latest)

        return list(self._rolling_frames)[-count:]
