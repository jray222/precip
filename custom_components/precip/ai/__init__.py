"""AI vision verification and plain-English forecast backends for Precip."""

from .anthropic import AnthropicBackend
from .base import (
    AIBackend,
    AIVerdict,
    MergedForecast,
    build_template_headline,
    merge_ai_with_deterministic,
)
from .gemini import GeminiBackend
from .ha_ai_task import HAAITaskBackend
from .openai_compat import OpenAICompatBackend, validate_openai_base_url

__all__ = [
    "AIBackend",
    "AIVerdict",
    "AnthropicBackend",
    "GeminiBackend",
    "HAAITaskBackend",
    "MergedForecast",
    "OpenAICompatBackend",
    "build_template_headline",
    "merge_ai_with_deterministic",
    "validate_openai_base_url",
]
