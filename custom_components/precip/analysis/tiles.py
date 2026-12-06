"""XYZ Web Mercator tile math, in-memory tile caching, stitching, and cropping."""

from __future__ import annotations

import io
import math
import time
from collections import OrderedDict
from dataclasses import dataclass

import numpy as np
from PIL import Image

from ..const import TILE_CACHE_MAX_ITEMS, TILE_CACHE_TTL_SEC

EARTH_CIRCUMFERENCE_KM = 40075.016686


@dataclass(frozen=True)
class BBox:
    """Geographic bounding box centered on a home location."""

    center_lat: float
    center_lon: float
    radius_km: float
    lat_min: float
    lon_min: float
    lat_max: float
    lon_max: float


def bbox_from_center(center_lat: float, center_lon: float, radius_km: float) -> BBox:
    """Create a geographic bounding box extending radius_km around center."""
    clamped_lat = max(-85.0, min(85.0, center_lat))
    dlat = radius_km / 111.32
    cos_lat = max(0.1, math.cos(math.radians(clamped_lat)))
    dlon = radius_km / (111.32 * cos_lat)
    return BBox(
        center_lat=clamped_lat,
        center_lon=center_lon,
        radius_km=radius_km,
        lat_min=max(-85.05, clamped_lat - dlat),
        lon_min=max(-180.0, center_lon - dlon),
        lat_max=min(85.05, clamped_lat + dlat),
        lon_max=min(180.0, center_lon + dlon),
    )


def choose_zoom(
    center_lat: float,
    radius_km: float,
    max_zoom: int = 8,
    min_zoom: int = 5,
    target_px: int = 512,
) -> int:
    """Pick XYZ zoom so 2 * radius_km fits near target_px (~512 px, usually z=7-8)."""
    span_km = max(10.0, 2.0 * radius_km)
    desired_km_per_px = span_km / float(target_px)
    cos_lat = max(0.15, math.cos(math.radians(center_lat)))
    # At zoom z, km/px = EARTH_CIRCUMFERENCE_KM * cos(lat) / (256 * 2^z)
    raw_z = math.log2((EARTH_CIRCUMFERENCE_KM * cos_lat) / (256.0 * desired_km_per_px))
    z = round(raw_z)
    return max(min_zoom, min(max_zoom, z))


def latlon_to_global_pixel(lat: float, lon: float, zoom: int) -> tuple[float, float]:
    """Convert (lat, lon) to Web Mercator global pixel coordinates at zoom (256 px tiles)."""
    lat_rad = math.radians(max(-85.05112878, min(85.05112878, lat)))
    n = 2.0**zoom
    px = ((lon + 180.0) / 360.0) * n * 256.0
    py = (
        (1.0 - math.log(math.tan(lat_rad) + (1.0 / math.cos(lat_rad))) / math.pi)
        / 2.0
        * n
        * 256.0
    )
    return px, py


def tiles_for_bbox(bbox: BBox, zoom: int) -> tuple[list[tuple[int, int]], tuple[int, int, int, int]]:
    """Return list of (x, y) tile coords and pixel crop box (left, top, right, bottom) on stitched canvas."""
    n_tiles = 2**zoom
    # Use symmetric pixel window around home center so home is always at the exact center pixel
    cx, cy = latlon_to_global_pixel(bbox.center_lat, bbox.center_lon, zoom)
    _, top_py = latlon_to_global_pixel(bbox.lat_max, bbox.center_lon, zoom)
    _, bot_py = latlon_to_global_pixel(bbox.lat_min, bbox.center_lon, zoom)
    left_px, _ = latlon_to_global_pixel(bbox.center_lat, bbox.lon_min, zoom)
    right_px, _ = latlon_to_global_pixel(bbox.center_lat, bbox.lon_max, zoom)

    half_span = max(
        16.0,
        abs(cx - left_px),
        abs(right_px - cx),
        abs(cy - top_py),
        abs(bot_py - cy),
    )

    min_px = int(math.floor(cx - half_span))
    max_px = int(math.ceil(cx + half_span))
    min_py = int(math.floor(cy - half_span))
    max_py = int(math.ceil(cy + half_span))

    tx_min = int(math.floor(min_px / 256.0))
    tx_max = int(math.floor((max_px - 1) / 256.0))
    ty_min = max(0, int(math.floor(min_py / 256.0)))
    ty_max = min(n_tiles - 1, int(math.floor((max_py - 1) / 256.0)))

    coords: list[tuple[int, int]] = []
    for ty in range(ty_min, ty_max + 1):
        for tx in range(tx_min, tx_max + 1):
            coords.append((tx % n_tiles, ty))

    origin_px = tx_min * 256
    origin_py = ty_min * 256
    crop_box = (
        min_px - origin_px,
        min_py - origin_py,
        max_px - origin_px,
        max_py - origin_py,
    )
    return coords, crop_box


def stitch_and_crop_tiles(
    tile_bytes_map: dict[tuple[int, int], bytes],
    bbox: BBox,
    zoom: int,
    output_size: int = 256,
) -> tuple[np.ndarray, bytes]:
    """Stitch 256x256 PNG tiles, crop symmetrically around home, and resize with NEAREST.

    NEAREST resampling is used intentionally so palette colors are never blended into
    synthetic intermediate RGB values before dBZ lookup.
    """
    n_tiles = 2**zoom
    cx, cy = latlon_to_global_pixel(bbox.center_lat, bbox.center_lon, zoom)
    _, top_py = latlon_to_global_pixel(bbox.lat_max, bbox.center_lon, zoom)
    _, bot_py = latlon_to_global_pixel(bbox.lat_min, bbox.center_lon, zoom)
    left_px, _ = latlon_to_global_pixel(bbox.center_lat, bbox.lon_min, zoom)
    right_px, _ = latlon_to_global_pixel(bbox.center_lat, bbox.lon_max, zoom)

    half_span = max(
        16.0,
        abs(cx - left_px),
        abs(right_px - cx),
        abs(cy - top_py),
        abs(bot_py - cy),
    )

    min_px = int(math.floor(cx - half_span))
    max_px = int(math.ceil(cx + half_span))
    min_py = int(math.floor(cy - half_span))
    max_py = int(math.ceil(cy + half_span))

    tx_min = int(math.floor(min_px / 256.0))
    tx_max = int(math.floor((max_px - 1) / 256.0))
    ty_min = max(0, int(math.floor(min_py / 256.0)))
    ty_max = min(n_tiles - 1, int(math.floor((max_py - 1) / 256.0)))

    canvas_w = max(256, (tx_max - tx_min + 1) * 256)
    canvas_h = max(256, (ty_max - ty_min + 1) * 256)
    canvas = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))

    for ty in range(ty_min, ty_max + 1):
        for tx in range(tx_min, tx_max + 1):
            wrapped_x = tx % n_tiles
            raw = tile_bytes_map.get((wrapped_x, ty))
            if not raw:
                continue
            try:
                tile_img = Image.open(io.BytesIO(raw)).convert("RGBA")
            except Exception:
                continue
            paste_x = (tx - tx_min) * 256
            paste_y = (ty - ty_min) * 256
            canvas.paste(tile_img, (paste_x, paste_y))

    origin_px = tx_min * 256
    origin_py = ty_min * 256
    crop_left = min_px - origin_px
    crop_top = min_py - origin_py
    crop_right = max_px - origin_px
    crop_bottom = max_py - origin_py

    cropped = canvas.crop((crop_left, crop_top, crop_right, crop_bottom))
    resized = cropped.resize((output_size, output_size), Image.Resampling.NEAREST)

    out_buf = io.BytesIO()
    resized.save(out_buf, format="PNG")
    return np.array(resized, dtype=np.uint8), out_buf.getvalue()


class TileCache:
    """Bounded in-memory cache for radar tiles keyed by (provider, z, x, y, timestamp)."""

    def __init__(
        self,
        ttl_seconds: float = TILE_CACHE_TTL_SEC,
        max_items: int = TILE_CACHE_MAX_ITEMS,
    ) -> None:
        self._ttl = ttl_seconds
        self._max_items = max_items
        self._store: OrderedDict[tuple[str, int, int, int, str], tuple[float, bytes]] = (
            OrderedDict()
        )

    def get(self, key: tuple[str, int, int, int, str]) -> bytes | None:
        """Return cached tile bytes if present and not expired."""
        entry = self._store.get(key)
        if entry is None:
            return None
        expires_at, payload = entry
        if time.monotonic() > expires_at:
            self._store.pop(key, None)
            return None
        self._store.move_to_end(key)
        return payload

    def set(self, key: tuple[str, int, int, int, str], payload: bytes) -> None:
        """Store tile bytes with TTL and LRU eviction."""
        now = time.monotonic()
        self._prune_expired(now)
        self._store[key] = (now + self._ttl, payload)
        self._store.move_to_end(key)
        while len(self._store) > self._max_items:
            self._store.popitem(last=False)

    def _prune_expired(self, now: float) -> None:
        expired = [k for k, (exp, _) in self._store.items() if now > exp]
        for k in expired:
            self._store.pop(k, None)

    def __len__(self) -> int:
        return len(self._store)
