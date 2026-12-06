"""Primary AI backend using Home Assistant's built-in ai_task.generate_data service (§6.1)."""

from __future__ import annotations

import asyncio
import logging
import os
import time
from pathlib import Path
from typing import Any

from homeassistant.core import HomeAssistant

from ..const import AI_TIMEOUT_SEC
from .base import AIBackend, AIVerdict, parse_ai_verdict
from .prompt import AI_TASK_STRUCTURE, SYSTEM_PROMPT, build_user_prompt

_LOGGER = logging.getLogger(__name__)


def _safe_write_no_symlink(target_dir: Path, filename: str, payload: bytes) -> bool:
    """Create target_dir and write filename only if neither directory nor file is a symlink."""
    if target_dir.is_symlink():
        return False
    target_dir.mkdir(parents=True, exist_ok=True)
    out_file = target_dir / filename
    if out_file.is_symlink():
        return False
    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(str(out_file), flags, 0o644)
    try:
        os.write(fd, payload)
    finally:
        os.close(fd)
    return True


def _write_media_attachment_sync(
    hass_config_dir: str,
    media_dirs: dict[str, str],
    png_bytes: bytes,
) -> str | None:
    """Write composite PNG under /media/precip/ (if available) or /config/precip/ and return media_content_id."""
    local_media_root = media_dirs.get("local")
    if not local_media_root and os.path.isdir("/media"):
        local_media_root = "/media"

    if local_media_root:
        target_dir = Path(local_media_root) / "precip"
        try:
            if _safe_write_no_symlink(target_dir, "latest_composite.png", png_bytes):
                return "media-source://media_source/local/precip/latest_composite.png"
        except OSError as err:
            _LOGGER.debug("Could not write to %s: %s", target_dir, err)

    fallback_dir = Path(hass_config_dir) / "precip"
    _safe_write_no_symlink(fallback_dir, "latest_composite.png", png_bytes)
    return None


class HAAITaskBackend(AIBackend):
    """AI backend delegating to Home Assistant's ai_task.generate_data service."""

    name = "ha_ai_task"

    def __init__(self, hass: HomeAssistant, entity_id: str | None = None) -> None:
        self._hass = hass
        self._entity_id = entity_id or None
        self.model_label = entity_id or "ai_task (preferred)"

    async def async_analyze(
        self,
        composite_png: bytes,
        facts: dict[str, Any],
    ) -> AIVerdict:
        """Invoke ai_task.generate_data with radar composite attachment and structured schema."""
        t0 = time.monotonic()
        media_dirs = getattr(self._hass.config, "media_dirs", {}) or {}
        media_uri = await self._hass.async_add_executor_job(
            _write_media_attachment_sync,
            self._hass.config.config_dir,
            dict(media_dirs),
            composite_png,
        )

        instructions = f"{SYSTEM_PROMPT}\n\n{build_user_prompt(facts, include_schema_hint=False)}"
        base_payload: dict[str, Any] = {
            "task_name": "Precip Radar Nowcast",
            "instructions": instructions,
            "structure": AI_TASK_STRUCTURE,
        }
        if self._entity_id:
            base_payload["entity_id"] = self._entity_id

        response: dict[str, Any] | None = None
        async with asyncio.timeout(AI_TIMEOUT_SEC):
            if media_uri:
                payload_with_media = {
                    **base_payload,
                    "attachments": [
                        {
                            "media_content_id": media_uri,
                            "media_content_type": "image/png",
                        }
                    ],
                }
                try:
                    response = await self._hass.services.async_call(
                        "ai_task",
                        "generate_data",
                        payload_with_media,
                        blocking=True,
                        return_response=True,
                    )
                except Exception as err:
                    _LOGGER.debug(
                        "ai_task with image attachment failed (%s), retrying with JSON facts only",
                        err,
                    )

            if response is None:
                response = await self._hass.services.async_call(
                    "ai_task",
                    "generate_data",
                    base_payload,
                    blocking=True,
                    return_response=True,
                )

        latency_ms = int((time.monotonic() - t0) * 1000)
        if not isinstance(response, dict):
            raise ValueError("ai_task.generate_data returned empty response")

        data_block = response.get("data", response)
        # Estimate tokens conservatively when HA ai_task abstracts provider token counts
        approx_in_tokens = (1500 if media_uri else 0) + max(250, len(instructions) // 4)
        approx_out_tokens = max(80, len(str(data_block)) // 4)

        return parse_ai_verdict(
            data_block,
            model=self.model_label,
            input_tokens=int(response.get("input_tokens", approx_in_tokens)),
            output_tokens=int(response.get("output_tokens", approx_out_tokens)),
            latency_ms=latency_ms,
        )
