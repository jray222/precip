"""Native SDK-free Google Gemini generateContent vision client (§6.2)."""

from __future__ import annotations

import asyncio
import base64
import re
import time
from typing import Any

import aiohttp

from ..const import AI_TIMEOUT_SEC, USER_AGENT
from .base import AIBackend, AIVerdict, parse_ai_verdict
from .prompt import SYSTEM_PROMPT, build_user_prompt

GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta/models"
SAFE_MODEL_RE = re.compile(r"^[A-Za-z0-9._-]+$")


class GeminiBackend(AIBackend):
    """Direct Google Gemini vision client over aiohttp."""

    name = "gemini"

    def __init__(
        self,
        session: aiohttp.ClientSession,
        api_key: str,
        model: str = "gemini-2.5-flash-lite",
    ) -> None:
        self._session = session
        self._api_key = api_key.strip()
        cleaned_model = model.strip().removeprefix("models/") or "gemini-2.5-flash-lite"
        if not SAFE_MODEL_RE.match(cleaned_model):
            raise ValueError(f"Invalid Gemini model identifier: {cleaned_model}")
        self._model = cleaned_model
        self.model_label = self._model

    async def async_analyze(
        self,
        composite_png: bytes,
        facts: dict[str, Any],
    ) -> AIVerdict:
        """Call Gemini generateContent using header authentication (no key in URL)."""
        t0 = time.monotonic()
        b64_img = base64.b64encode(composite_png).decode("ascii")
        url = f"{GEMINI_API_BASE}/{self._model}:generateContent"

        headers = {
            "Content-Type": "application/json",
            "x-goog-api-key": self._api_key,
            "User-Agent": USER_AGENT,
        }
        body: dict[str, Any] = {
            "systemInstruction": {"parts": [{"text": SYSTEM_PROMPT}]},
            "contents": [
                {
                    "role": "user",
                    "parts": [
                        {"text": build_user_prompt(facts)},
                        {
                            "inlineData": {
                                "mimeType": "image/png",
                                "data": b64_img,
                            }
                        },
                    ],
                }
            ],
            "generationConfig": {
                "temperature": 0.1,
                "maxOutputTokens": 350,
                "responseMimeType": "application/json",
            },
        }

        async with asyncio.timeout(AI_TIMEOUT_SEC):
            try:
                async with self._session.post(
                    url, headers=headers, json=body, allow_redirects=False
                ) as resp:
                    if resp.status >= 400:
                        raise RuntimeError(f"Gemini HTTP {resp.status}")
                    payload = await resp.json()
            except aiohttp.ClientError as err:
                raise RuntimeError(f"Gemini network error ({type(err).__name__})") from None

        latency_ms = int((time.monotonic() - t0) * 1000)
        candidates = payload.get("candidates") or []
        if not candidates:
            raise ValueError("Gemini returned no candidates")

        parts = candidates[0].get("content", {}).get("parts") or []
        text_out = "".join(p.get("text", "") for p in parts if isinstance(p, dict))
        usage = payload.get("usageMetadata") or {}
        in_tok = int(usage.get("promptTokenCount") or 1600)
        out_tok = int(usage.get("candidatesTokenCount") or 160)

        return parse_ai_verdict(
            text_out,
            model=self._model,
            input_tokens=in_tok,
            output_tokens=out_tok,
            latency_ms=latency_ms,
        )
