"""Provider router for the LLM Council.

Both NVIDIA Build/NIM and OpenAI expose an OpenAI-compatible
``/chat/completions`` endpoint, so a single httpx client works for both --
only the base URL and API key differ. ``resolve_provider`` picks the target
per model:

- a model listed in ``config.OPENAI_MODELS`` -> OpenAI  (empty set by default)
- every other model -> NVIDIA (all council models, title gen, API chairman if NVIDIA-hosted)

Config attributes are read at call time (not import time) so tests can patch
them without re-importing the module.
"""

import asyncio
from typing import Any, Dict, List, NamedTuple, Optional

import httpx

from . import config


class Provider(NamedTuple):
    """Resolved target for a model call."""
    name: str        # "openai" or "nvidia"
    base_url: str
    api_key: Optional[str]

    @property
    def url(self) -> str:
        """Full chat-completions endpoint for this provider."""
        return self.base_url.rstrip("/") + "/chat/completions"


def resolve_provider(model: str) -> Provider:
    """Return the provider that should serve ``model``."""
    if model in config.OPENAI_MODELS:
        return Provider("openai", config.OPENAI_BASE_URL, config.OPENAI_API_KEY)
    return Provider("nvidia", config.NVIDIA_BASE_URL, config.NVIDIA_API_KEY)


async def query_model(
    model: str,
    messages: List[Dict[str, str]],
    timeout: float = 150.0,
) -> Optional[Dict[str, Any]]:
    """
    Query a single model via its resolved provider.

    Args:
        model: Model identifier (e.g. "gpt-5.5" or "z-ai/glm-5.1")
        messages: List of message dicts with 'role' and 'content'
        timeout: Request timeout in seconds

    Returns:
        Response dict with 'content' and optional 'reasoning_details',
        or None if the call failed.
    """
    provider = resolve_provider(model)

    if not provider.api_key:
        print(
            f"Error querying model {model}: missing API key for "
            f"provider '{provider.name}'"
        )
        return None

    headers = {
        "Authorization": f"Bearer {provider.api_key}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": model,
        "messages": messages,
    }

    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.post(provider.url, headers=headers, json=payload)
            response.raise_for_status()

            data = response.json()
            message = data["choices"][0]["message"]

            return {
                "content": message.get("content"),
                "reasoning_details": message.get("reasoning_details"),
            }

    except Exception as e:
        print(f"Error querying model {model} via {provider.name}: {e}")
        return None


async def query_models_parallel(
    models: List[str],
    messages: List[Dict[str, str]],
) -> Dict[str, Optional[Dict[str, Any]]]:
    """
    Query multiple models in parallel (each routed independently).

    Args:
        models: List of model identifiers
        messages: List of message dicts to send to each model

    Returns:
        Dict mapping model identifier to response dict (or None if failed).
    """
    tasks = [query_model(model, messages) for model in models]
    responses = await asyncio.gather(*tasks)
    return {model: response for model, response in zip(models, responses)}
