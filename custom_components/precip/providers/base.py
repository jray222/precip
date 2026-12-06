"""Base classes and shared helpers for radar providers."""

from __future__ import annotations

import asyncio
from abc import ABC, abstractmethod
from collections.abc import Callable
from dataclasses import dataclass
from datetime import datetime
from typing import Any

import aiohttp
import numpy as np

from ..analysis.palette import rgba_to_dbz
from ..analysis.tiles import BBox, TileCache, stitch_and_crop_tiles
from ..const import ANALYSIS_GRID_SIZE, USER_AGENT

ExecutorRunner = Callable[..., asyncio.Future[Any]]


@dataclass
class RadarFrame:
    """Single normalized radar reflectivity frame."""

    timestamp: datetime
    intensity_grid: np.ndarray  # float32 dBZ grid (ANALYSIS_GRID_SIZE x ANALYSIS_GRID_SIZE)
    source_key: str
    raw_png_bytes: bytes


async def default_executor_runner(func: Callable[..., Any], *args: Any) -> Any:
    """Run CPU-bound Pillow/numpy work in the default thread pool."""
    loop = asyncio.get_running_loop()
    return await loop.run_in_executor(None, func, *args)


def decode_stitched_frame_sync(
    tile_bytes_map: dict[tuple[int, int], bytes],
    bbox: BBox,
    zoom: int,
    provider_key: str,
    grid_size: int = ANALYSIS_GRID_SIZE,
) -> tuple[np.ndarray, bytes]:
    """Synchronously stitch tiles, crop around home, and map colors to dBZ."""
    rgba, png_bytes = stitch_and_crop_tiles(
        tile_bytes_map=tile_bytes_map,
        bbox=bbox,
        zoom=zoom,
        output_size=grid_size,
    )
    dbz = rgba_to_dbz(rgba, provider_key)
    return dbz, png_bytes


class RadarProvider(ABC):
    """Abstract base class for radar imagery providers."""

    key: str
    name: str
    coverage: str  # "global" | "us"
    requires_api_key: bool = False
    max_zoom: int = 8

    def __init__(
        self,
        session: aiohttp.ClientSession,
        tile_cache: TileCache,
        executor_runner: ExecutorRunner | None = None,
        api_key: str | None = None,
    ) -> None:
        self._session = session
        self._cache = tile_cache
        self._run_in_executor = executor_runner or default_executor_runner
        self._api_key = api_key

    @property
    def headers(self) -> dict[str, str]:
        """Standard HTTP headers with required User-Agent."""
        return {"User-Agent": USER_AGENT}

    async def _fetch_bytes(
        self, url: str, timeout_sec: float = 15.0, max_bytes: int = 8 * 1024 * 1024
    ) -> bytes:
        """GET binary payload from a fixed provider URL with redirect & size guards."""
        timeout = aiohttp.ClientTimeout(total=timeout_sec)
        try:
            async with self._session.get(
                url,
                headers=self.headers,
                timeout=timeout,
                allow_redirects=False,
            ) as resp:
                if resp.status >= 400:
                    raise RuntimeError(f"HTTP {resp.status} from {self.key}")
                chunks: list[bytes] = []
                total = 0
                async for chunk in resp.content.iter_chunked(65536):
                    total += len(chunk)
                    if total > max_bytes:
                        raise ValueError(f"Response from {self.key} exceeded {max_bytes} bytes")
                    chunks.append(chunk)
                return b"".join(chunks)
        except aiohttp.ClientError as err:
            raise RuntimeError(f"{self.key} network error ({type(err).__name__})") from None

    async def _fetch_cached_tile(
        self,
        url: str,
        z: int,
        x: int,
        y: int,
        timestamp_key: str,
    ) -> bytes:
        """Fetch an XYZ tile with 3-hour in-memory caching."""
        cache_key = (self.key, z, x, y, timestamp_key)
        cached = self._cache.get(cache_key)
        if cached is not None:
            return cached
        data = await self._fetch_bytes(url)
        self._cache.set(cache_key, data)
        return data

    @abstractmethod
    async def async_get_frames(
        self,
        bbox: BBox,
        zoom: int,
        count: int = 6,
    ) -> list[RadarFrame]:
        """Fetch and normalize recent radar frames ordered oldest -> newest."""
