"""
Response parsing utilities for LLM API responses.

This module handles extraction and cleaning of content and usage data
from various LLM API response formats.
"""

from typing import Dict, Any, Tuple


def extract_content_and_usage(response: Any) -> Tuple[str, Dict[str, Any]]:
    """
    Extract content and usage information from an LLM API response.

    Args:
        response: The API response object from OpenAI/OpenRouter

    Returns:
        Tuple of (content string, usage dictionary)
    """
    # Extract content from chat response
    content = ""
    if hasattr(response, "choices") and response.choices:
        message = response.choices[0].message
        content = message.content or ""

    # Extract usage data with multiple format handling
    usage = extract_usage_data(response)

    return content, usage


def extract_usage_data(response: Any) -> Dict[str, Any]:
    """
    Extract usage data from various response formats.

    Handles OpenAI v1.x object formats with model_dump(), dict(),
    or direct attribute access.

    Args:
        response: The API response object

    Returns:
        Dictionary with prompt_tokens, completion_tokens, total_tokens
    """
    usage = getattr(response, "usage", {})

    # Handle various usage object formats. model_dump()/dict() preserve
    # OpenRouter's extra fields: `cost` (USD billed by OpenRouter for the
    # call), `is_byok` and `cost_details`.
    if hasattr(usage, "model_dump"):
        usage = usage.model_dump()
    elif hasattr(usage, "dict"):
        usage = usage.dict()
    elif isinstance(usage, dict):
        # Copy: the BYOK adjustment below must not alter the caller's object,
        # or a second extraction of the same response would add it twice.
        usage = dict(usage)
    elif not isinstance(usage, dict):
        # Convert object attributes to dict
        usage = {
            "prompt_tokens": getattr(usage, "prompt_tokens", 0),
            "completion_tokens": getattr(usage, "completion_tokens", 0),
            "total_tokens": getattr(usage, "total_tokens", 0),
            "cost": getattr(usage, "cost", None),
        }

    # Ensure all required keys exist
    usage.setdefault("prompt_tokens", 0)
    usage.setdefault("completion_tokens", 0)
    usage.setdefault("total_tokens", 0)

    # Calls that run on the account's own provider key (BYOK) are not billed
    # by OpenRouter, so `cost` comes back 0 (or only OpenRouter's fee) and the
    # provider's charge is reported separately. Fold it into `cost` so the
    # figure that is summed and logged includes the provider's charge as
    # OpenRouter reports it.
    if usage.get("is_byok"):
        upstream = (usage.get("cost_details") or {}).get("upstream_inference_cost")
        if isinstance(upstream, (int, float)):
            cost = usage.get("cost")
            usage["cost"] = (cost if isinstance(cost, (int, float)) else 0) + upstream

    # Carry the OpenRouter generation id so each billed call is attributable
    # (and can be reconciled post-hoc via /api/v1/generation if needed).
    gen_id = getattr(response, "id", None)
    if gen_id is not None:
        usage["generation_id"] = gen_id

    return usage
