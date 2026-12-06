"""RainViewer public Weather Maps API radar provider (past frames only)."""

from __future__ import annotations

import asyncio
import re
from datetime import UTC, datetime
from urllib.parse import urlparse

from ..analysis.tiles import BBox, tiles_for_bbox
from ..const import PROVIDER_RAINVIEWER
from .base import RadarFrame, RadarProvider, decode_stitched_frame_sync

RAINVIEWER_MAPS_URL = "https://api.rainviewer.com/public/weather-maps.json"
DEFAULT_TILE_HOST = "https://tilecache.rainviewer.com"
SAFE_RV_PATH_RE = re.compile(r"^/[A-Za-z0-9_/-]+$")


def _validated_rainviewer_host(host: str | None) -> str:
    """Ensure host comes strictly from *.rainviewer.com over HTTPS."""
    if not host:
        return DEFAULT_TILE_HOST
    parsed = urlparse(host)
    hostname = (parsed.hostname or "").lower()
    if parsed.scheme == "https" and (
        hostname == "rainviewer.com" or hostname.endswith(".rainviewer.com")
    ):
        return f"https://{hostname}"
    return DEFAULT_TILE_HOST


class RainViewerProvider(RadarProvider):
    """Global radar imagery from RainViewer's public Weather Maps API."""

    key = PROVIDER_RAINVIEWER
    name = "RainViewer"
    coverage = "global"
    requires_api_key = False
    # RainViewer public tier caps zoom at z=7
    max_zoom = 7

    async def async_get_frames(
        self,
        bbox: BBox,
        zoom: int,
        count: int = 6,
    ) -> list[RadarFrame]:
        """Fetch past radar frames from RainViewer and extrapolate locally."""
        z = max(4, min(self.max_zoom, zoom))
        async with self._session.get(
            RAINVIEWER_MAPS_URL, headers=self.headers, allow_redirects=False
        ) as resp:
            if resp.status >= 400:
                raise RuntimeError(f"RainViewer HTTP {resp.status}")
            meta = await resp.json()

        host = _validated_rainviewer_host(meta.get("host"))
        past = meta.get("radar", {}).get("past") or []
        if not past:
            return []

        selected = past[-count:]
        tile_coords, _ = tiles_for_bbox(bbox, z)

        async def _build_frame(entry: dict) -> RadarFrame | None:
            ts_unix = int(entry["time"])
            path = str(entry["path"])
            if not SAFE_RV_PATH_RE.fullmatch(path) or ".." in path:
                return None
            ts_key = str(ts_unix)

            async def _get_one(tx: int, ty: int) -> tuple[tuple[int, int], bytes | None]:
                # Color scheme 2 = Universal Blue, 0_0 = no smoothing, no snow palette shift
                url = f"{host}{path}/256/{z}/{tx}/{ty}/2/0_0.png"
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
                timestamp=datetime.fromtimestamp(ts_unix, tz=UTC),
                intensity_grid=dbz_grid,
                source_key=self.key,
                raw_png_bytes=png_bytes,
            )

        built = await asyncio.gather(*(_build_frame(item) for item in selected))
        return [f for f in built if f is not None]
