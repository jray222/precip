"""Native SDK-free Anthropic Claude Messages API vision client (§6.2)."""

from __future__ import annotations

import asyncio
import base64
import time
from typing import Any

import aiohttp

from ..const import AI_TIMEOUT_SEC, USER_AGENT
from .base import AIBackend, AIVerdict, parse_ai_verdict
from .prompt import SYSTEM_PROMPT, build_user_prompt

ANTHROPIC_MESSAGES_URL = "https://api.anthropic.com/v1/messages"
ANTHROPIC_VERSION = "2023-06-01"


class AnthropicBackend(AIBackend):
    """Direct Anthropic Claude vision client over aiohttp."""

    name = "anthropic"

    def __init__(
        self,
        session: aiohttp.ClientSession,
        api_key: str,
        model: str = "claude-haiku-4-5",
    ) -> None:
        self._session = session
        self._api_key = api_key.strip()
        self._model = model.strip() or "claude-haiku-4-5"
        self.model_label = self._model

    async def async_analyze(
        self,
        composite_png: bytes,
        facts: dict[str, Any],
    ) -> AIVerdict:
        """Call Anthropic Messages API with PNG vision block."""
        t0 = time.monotonic()
        b64_img = base64.b64encode(composite_png).decode("ascii")

        headers = {
            "Content-Type": "application/json",
            "x-api-key": self._api_key,
            "anthropic-version": ANTHROPIC_VERSION,
            "User-Agent": USER_AGENT,
        }
        body = {
            "model": self._model,
            "max_tokens": 350,
            "temperature": 0.1,
            "system": SYSTEM_PROMPT,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image",
                            "source": {
                                "type": "base64",
                                "media_type": "image/png",
                                "data": b64_img,
                            },
                        },
                        {
                            "type": "text",
                            "text": build_user_prompt(facts),
                        },
                    ],
                }
            ],
        }

        async with asyncio.timeout(AI_TIMEOUT_SEC):
            try:
                async with self._session.post(
                    ANTHROPIC_MESSAGES_URL,
                    headers=headers,
                    json=body,
                    allow_redirects=False,
                ) as resp:
                    if resp.status >= 400:
                        raise RuntimeError(f"Anthropic HTTP {resp.status}")
                    payload = await resp.json()
            except aiohttp.ClientError as err:
                raise RuntimeError(f"Anthropic network error ({type(err).__name__})") from None

        latency_ms = int((time.monotonic() - t0) * 1000)
        blocks = payload.get("content") or []
        text_out = "".join(
            b.get("text", "") for b in blocks if isinstance(b, dict) and b.get("type") == "text"
        )
        usage = payload.get("usage") or {}
        in_tok = int(usage.get("input_tokens") or 1800)
        out_tok = int(usage.get("output_tokens") or 180)

        return parse_ai_verdict(
            text_out,
            model=self._model,
            input_tokens=in_tok,
            output_tokens=out_tok,
            latency_ms=latency_ms,
        )
