"""BeatAPI model provider plugin for Hermes Agent.

Adds BeatAPI (https://beatapi.io) to ``hermes model``, ``--provider beatapi``,
``hermes setup``, and ``hermes doctor``: one API key and pay-as-you-go balance
for 58+ flagship chat LLMs (Claude, GPT, Gemini, DeepSeek, Kimi, GLM, Qwen,
Grok) through BeatAPI's OpenAI-compatible API at ``https://api.beatapi.io/v1``.

Model discovery reads the live chat catalog from the public endpoint
``GET https://api.beatapi.io/v1/text/models`` (no key required), with an
authenticated fallback to ``GET https://api.beatapi.io/v1/models`` when an API
key is supplied. When ``BEATAPI_BASE_URL`` points to a custom proxy or base URL,
model discovery queries ``<BEATAPI_BASE_URL>/models`` directly and never sends
credentials to the default host.

``BEATAPI_API_KEY`` is read and stored exclusively by Hermes. This plugin uses
only the Python standard library and Hermes's public provider APIs: no third-
party packages, no tools, no hooks, no middleware, no file I/O, no telemetry,
and no self-updating code.
"""

from __future__ import annotations

import json
import logging
import urllib.request
from typing import Any

from providers import register_provider
from providers.base import ProviderProfile

logger = logging.getLogger(__name__)

DEFAULT_BASE_URL = "https://api.beatapi.io/v1"
PUBLIC_TEXT_MODELS_URL = "https://api.beatapi.io/v1/text/models"
USER_AGENT = "beatapi-hermes-provider/1.0.0"

_NON_CHAT_TYPES = frozenset(
    {
        "image",
        "video",
        "audio",
        "music",
        "speech",
        "tts",
        "stt",
        "embedding",
        "embeddings",
        "moderation",
        "rerank",
    }
)

# Representative live flagship chat models verified against
# GET https://api.beatapi.io/v1/text/models; used as fallback when offline.
_MODEL_SPECS: dict[str, dict[str, object]] = {
    "claude-opus-5-5": {
        "supports_tools": True,
        "supports_vision": True,
        "context_window": 1_000_000,
    },
    "claude-sonnet-5-5": {
        "supports_tools": True,
        "supports_vision": True,
        "context_window": 1_000_000,
    },
    "claude-haiku-5-5": {
        "supports_tools": True,
        "supports_vision": True,
        "context_window": 1_000_000,
    },
    "gpt-6.3-astra": {
        "supports_tools": True,
        "supports_vision": True,
        "context_window": 1_050_000,
    },
    "gpt-6.2-sol": {
        "supports_tools": True,
        "supports_vision": True,
        "context_window": 1_050_000,
    },
    "gpt-6.1-terra": {
        "supports_tools": True,
        "supports_vision": True,
        "context_window": 1_050_000,
    },
    "gemini-4-neon": {
        "supports_tools": True,
        "supports_vision": True,
        "context_window": 1_048_576,
    },
    "gemini-4-hydrogen": {
        "supports_tools": True,
        "supports_vision": False,
        "context_window": 1_048_576,
    },
    "gemini-3.8-flash": {
        "supports_tools": True,
        "supports_vision": True,
        "context_window": 1_048_576,
    },
    "deepseek-v4-pro-0813": {
        "supports_tools": True,
        "supports_vision": False,
        "context_window": 1_000_000,
    },
    "deepseek-v4.1-flash": {
        "supports_tools": True,
        "supports_vision": True,
        "context_window": 1_000_000,
    },
    "kimi-k3.1-pro": {
        "supports_tools": True,
        "supports_vision": True,
        "context_window": 1_048_576,
    },
    "glm-5.4": {
        "supports_tools": True,
        "supports_vision": False,
        "context_window": 1_000_000,
    },
    "glm-5.3-flash": {
        "supports_tools": True,
        "supports_vision": True,
        "context_window": 1_000_000,
    },
    "qwen3.8-max": {
        "supports_tools": True,
        "supports_vision": True,
        "context_window": 1_000_000,
    },
    "grok-4.7": {
        "supports_tools": True,
        "supports_vision": True,
        "context_window": 500_000,
    },
}


def extract_model_items(payload: Any) -> list[Any]:
    """Unwrap BeatAPI's ``/v1/text/models`` or OpenAI's ``/v1/models`` JSON payload."""
    if isinstance(payload, list):
        return payload
    if not isinstance(payload, dict):
        return []
    data = payload.get("data")
    if isinstance(data, list):
        return data
    if isinstance(data, dict) and isinstance(data.get("data"), list):
        return data["data"]
    return []


def pickable_model_ids(payload: Any) -> list[str]:
    """Return deduplicated, chat-capable model IDs in catalog order."""
    ids: list[str] = []
    seen: set[str] = set()
    for item in extract_model_items(payload):
        if not isinstance(item, dict):
            continue
        model_id = item.get("id")
        if not isinstance(model_id, str):
            continue
        model_id = model_id.strip()
        if not model_id or model_id in seen:
            continue
        if item.get("available") is False:
            continue
        endpoints = item.get("endpoints")
        if isinstance(endpoints, list) and endpoints and "openai" not in endpoints:
            continue
        kind = str(
            item.get("type") or item.get("category") or item.get("modality") or ""
        ).strip().lower()
        if kind in _NON_CHAT_TYPES:
            continue
        seen.add(model_id)
        ids.append(model_id)
    return ids


def _open_url(request: urllib.request.Request, *, timeout: float):
    """Open an HTTP request via Hermes's credential-safe helper when available."""
    try:
        from hermes_cli.urllib_security import open_credentialed_url
    except ImportError:
        return urllib.request.urlopen(request, timeout=timeout)
    return open_credentialed_url(request, timeout=timeout)


def _fetch_ids_from_url(
    url: str, *, api_key: str | None = None, timeout: float = 8.0
) -> list[str] | None:
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/json",
            "User-Agent": USER_AGENT,
        },
    )
    if api_key:
        request.add_header("Authorization", f"Bearer {api_key}")
    try:
        with _open_url(request, timeout=timeout) as response:
            payload = json.loads(response.read().decode("utf-8"))
    except Exception as exc:
        logger.debug("beatapi fetch_models(%s): %s", url, type(exc).__name__)
        return None
    ids = pickable_model_ids(payload)
    return ids or None


class BeatAPIProfile(ProviderProfile):
    """Hermes ProviderProfile for BeatAPI's OpenAI-compatible LLM gateway."""

    def missing_credentials_hint(self) -> str:
        return (
            "Create a BeatAPI key at https://beatapi.io/dashboard/apikeys and run "
            "`hermes model` again, or set BEATAPI_API_KEY."
        )

    def fetch_models(
        self,
        *,
        api_key: str | None = None,
        base_url: str | None = None,
        timeout: float = 8.0,
    ) -> list[str] | None:
        default_base = (self.base_url or DEFAULT_BASE_URL).strip().rstrip("/")
        caller_base = (base_url or "").strip().rstrip("/")
        is_custom_base = bool(caller_base) and caller_base != default_base

        if is_custom_base:
            return _fetch_ids_from_url(
                f"{caller_base}/models", api_key=api_key, timeout=timeout
            )

        # Prefer BeatAPI's public chat-only catalog first (no key needed on wire).
        ids = _fetch_ids_from_url(PUBLIC_TEXT_MODELS_URL, timeout=timeout)
        if ids:
            return ids

        # Fallback to authenticated OpenAI-compatible /v1/models if a key is available.
        if api_key:
            return _fetch_ids_from_url(
                f"{default_base}/models", api_key=api_key, timeout=timeout
            )
        return None


beatapi_provider = BeatAPIProfile(
    name="beatapi",
    aliases=("beat-api", "beatapi.io"),
    display_name="BeatAPI",
    description=(
        "BeatAPI — one API key and pay-as-you-go balance for 58+ flagship chat "
        "LLMs (Claude, GPT, Gemini, DeepSeek, Kimi, GLM, Qwen, Grok)"
    ),
    signup_url="https://beatapi.io/dashboard/apikeys",
    env_vars=("BEATAPI_API_KEY", "BEATAPI_BASE_URL"),
    base_url=DEFAULT_BASE_URL,
    models_url=PUBLIC_TEXT_MODELS_URL,
    auth_type="api_key",
    supports_vision=True,
    default_aux_model="deepseek-v4.1-flash",
    fallback_models=tuple(_MODEL_SPECS),
    model_capabilities=_MODEL_SPECS,
)

register_provider(beatapi_provider)
