"""Iowa State University Environmental Mesonet (IEM) NEXRAD n0q composite provider."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta

from ..analysis.tiles import BBox, tiles_for_bbox
from ..const import PROVIDER_IEM_NEXRAD
from .base import RadarFrame, RadarProvider, decode_stitched_frame_sync

IEM_TILE_BASE = "https://mesonet.agron.iastate.edu/cache/tile.py/1.0.0"

# Timestamped 5-minute layers provided by IEM TileCache (oldest -> newest)
IEM_TIME_OFFSETS: list[tuple[int, str]] = [
    (25, "nexrad-n0q-900913-m25m"),
    (20, "nexrad-n0q-900913-m20m"),
    (15, "nexrad-n0q-900913-m15m"),
    (10, "nexrad-n0q-900913-m10m"),
    (5, "nexrad-n0q-900913-m05m"),
    (0, "nexrad-n0q-900913"),
]


class IEMNexradProvider(RadarProvider):
    """US high-resolution NEXRAD base reflectivity mosaic from Iowa State Mesonet."""

    key = PROVIDER_IEM_NEXRAD
    name = "IEM NEXRAD (US)"
    coverage = "us"
    requires_api_key = False
    max_zoom = 8

    async def async_get_frames(
        self,
        bbox: BBox,
        zoom: int,
        count: int = 6,
    ) -> list[RadarFrame]:
        """Fetch recent 5-minute timestamped NEXRAD composite tiles."""
        z = max(5, min(self.max_zoom, zoom))
        tile_coords, _ = tiles_for_bbox(bbox, z)

        now_utc = datetime.now(tz=UTC)
        # Snap reference time down to nearest 5-minute boundary for cache reuse
        floored_minute = (now_utc.minute // 5) * 5
        anchor = now_utc.replace(minute=floored_minute, second=0, microsecond=0)

        chosen_layers = IEM_TIME_OFFSETS[-max(1, min(len(IEM_TIME_OFFSETS), count)) :]

        async def _build_frame(minutes_ago: int, layer: str) -> RadarFrame | None:
            frame_ts = anchor - timedelta(minutes=minutes_ago)
            ts_key = frame_ts.strftime("%Y%m%d%H%M")

            async def _get_one(tx: int, ty: int) -> tuple[tuple[int, int], bytes | None]:
                url = f"{IEM_TILE_BASE}/{layer}/{z}/{tx}/{ty}.png"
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
                return None

            dbz_grid, png_bytes = await self._run_in_executor(
                decode_stitched_frame_sync,
                tile_map,
                bbox,
                z,
                self.key,
            )
            return RadarFrame(
                timestamp=frame_ts,
                intensity_grid=dbz_grid,
                source_key=self.key,
                raw_png_bytes=png_bytes,
            )

        built = await asyncio.gather(
            *(_build_frame(mins, layer) for mins, layer in chosen_layers)
        )
        return [f for f in built if f is not None]
