"""OpenAI-compatible multimodal AI client (OpenAI, OpenRouter, Groq, Together, Ollama, LM Studio)."""

from __future__ import annotations

import asyncio
import base64
import ipaddress
import time
from typing import Any
from urllib.parse import urlparse

import aiohttp

from ..const import AI_TIMEOUT_SEC, USER_AGENT
from .base import AIBackend, AIVerdict, parse_ai_verdict
from .prompt import SYSTEM_PROMPT, build_user_prompt

DEFAULT_OPENAI_BASE_URL = "https://api.openai.com/v1"

BLOCKED_METADATA_HOSTS = {
    "169.254.169.254",
    "metadata.google.internal",
    "metadata.goog",
    "100.100.100.200",
    "fd00:ec2::254",
}

AWS_IMDSV6 = ipaddress.ip_address("fd00:ec2::254")
ALIBABA_METADATA_IP = ipaddress.ip_address("100.100.100.200")


def _is_blocked_ip(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    """Return True if IP is link-local, metadata, multicast, or unspecified."""
    if isinstance(ip, ipaddress.IPv6Address) and ip.ipv4_mapped is not None:
        return _is_blocked_ip(ip.ipv4_mapped)
    if ip in (AWS_IMDSV6, ALIBABA_METADATA_IP):
        return True
    return bool(ip.is_link_local or ip.is_multicast or ip.is_unspecified)


def validate_openai_base_url(raw_url: str) -> str:
    """Validate OpenAI-compatible base URL as clean http(s) and block metadata SSRF (§13)."""
    cleaned = (raw_url or DEFAULT_OPENAI_BASE_URL).strip().rstrip("/")
    if "\\" in cleaned:
        raise ValueError("Backslashes are not permitted in base URL")
    parsed = urlparse(cleaned)
    if parsed.scheme not in ("http", "https") or not parsed.hostname:
        raise ValueError("Base URL must start with http:// or https:// and include a hostname")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError("Embedded credentials in base URL are not permitted")
    if parsed.query or parsed.fragment:
        raise ValueError("Query strings and fragments in base URL are not permitted")

    host_lower = parsed.hostname.lower().rstrip(".")
    if host_lower in BLOCKED_METADATA_HOSTS:
        raise ValueError("Cloud metadata endpoints are not permitted")

    # Block non-canonical integer/hex/octal IPv4 literals (e.g. 2852039166, 0xa9fea9fe)
    if host_lower.isdigit() or host_lower.startswith("0x"):
        raise ValueError("Non-canonical IP literals are not permitted")

    try:
        ip = ipaddress.ip_address(host_lower)
        if _is_blocked_ip(ip):
            raise ValueError("Link-local, metadata, or multicast addresses are not permitted")
    except ValueError as err:
        if "not permitted" in str(err):
            raise

    return cleaned


class OpenAICompatBackend(AIBackend):
    """SDK-free OpenAI-compatible chat completions vision client."""

    name = "openai_compat"

    def __init__(
        self,
        session: aiohttp.ClientSession,
        model: str,
        api_key: str | None = None,
        base_url: str = DEFAULT_OPENAI_BASE_URL,
    ) -> None:
        self._session = session
        self._model = model.strip() or "gpt-4o-mini"
        self._api_key = (api_key or "").strip()
        self._base_url = validate_openai_base_url(base_url)
        self.model_label = self._model

    async def async_analyze(
        self,
        composite_png: bytes,
        facts: dict[str, Any],
    ) -> AIVerdict:
        """Send 768x768 composite PNG + JSON facts to /chat/completions."""
        t0 = time.monotonic()
        b64_img = base64.b64encode(composite_png).decode("ascii")
        endpoint = (
            f"{self._base_url}/chat/completions"
            if not self._base_url.endswith("/chat/completions")
            else self._base_url
        )

        headers: dict[str, str] = {
            "Content-Type": "application/json",
            "User-Agent": USER_AGENT,
        }
        if self._api_key:
            headers["Authorization"] = f"Bearer {self._api_key}"

        body: dict[str, Any] = {
            "model": self._model,
            "max_tokens": 350,
            "temperature": 0.1,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": build_user_prompt(facts)},
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/png;base64,{b64_img}",
                                "detail": "low",
                            },
                        },
                    ],
                },
            ],
        }

        async with asyncio.timeout(AI_TIMEOUT_SEC):
            try:
                async with self._session.post(
                    endpoint, headers=headers, json=body, allow_redirects=False
                ) as resp:
                    if resp.status >= 400:
                        raise RuntimeError(f"OpenAI-compatible endpoint HTTP {resp.status}")
                    payload = await resp.json()
            except aiohttp.ClientError as err:
                raise RuntimeError(f"OpenAI-compatible network error ({type(err).__name__})") from None

        latency_ms = int((time.monotonic() - t0) * 1000)
        choices = payload.get("choices") or []
        if not choices:
            raise ValueError("OpenAI-compatible endpoint returned no choices")

        content = choices[0].get("message", {}).get("content") or ""
        usage = payload.get("usage") or {}
        in_tok = int(usage.get("prompt_tokens") or 1800)
        out_tok = int(usage.get("completion_tokens") or 180)

        return parse_ai_verdict(
            content,
            model=self._model,
            input_tokens=in_tok,
            output_tokens=out_tok,
            latency_ms=latency_ms,
        )
