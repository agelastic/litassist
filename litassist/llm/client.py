"""
LLM Client for LitAssist.

This module provides a unified interface for chat completions across different LLM providers,
handling parameter management and response processing.
"""

import time
import logging
from datetime import datetime
from typing import List, Dict, Any, Tuple, Optional

from litassist.timing import timed
from litassist.logging import save_log
from litassist.utils.core import heartbeat
from litassist.utils.formatting import success_message
from litassist.prompts import PROMPTS
from litassist.citation.exceptions import CitationVerificationError

from .api_handlers import execute_api_call_with_retry
from .verification import LLMVerificationMixin
from .response_parser import extract_content_and_usage, extract_usage_data
from .usage import merge_usage
from .retry_handler import handle_citation_retry
from .citation_handler import process_citation_verification, handle_retry_failure
from .tools import get_tool_definitions, execute_tool, format_tool_response
from .parameter_handler import (
    get_model_parameters,
    supports_system_messages,
)


logger = logging.getLogger(__name__)


# Parameter handling functions now imported from parameter_handler.py
# Model configuration data imported from model_profiles.py

class LLMClient(LLMVerificationMixin):
    """
    Wrapper for LLM API calls with support for completions and self-verification.

    This class provides a unified interface for chat completions across different LLM
    providers, handling parameter management and response processing. It supports both
    creative (high temperature) and deterministic (low temperature) generation, as well
    as legal self-critique verification.

    Attributes:
        model: The model identifier to use for completions (provider/model slug).
        default_params: Default parameters dictionary for completions.

    Example:
        ```python
        # Initialize client with default parameters
        client = LLMClient("<provider>/<model>", temperature=0.2, top_p=0.8)

        # Run a completion
        content, usage = client.complete([
            {"role": "system", "content": "Australian law only."},
            {"role": "user", "content": "Explain adverse possession."}
        ])

        # Optional verification
        if needs_verification:
            corrections = client.verify(content)
        ```
    """

    def __init__(self, model: str, **default_params):
        """
        Initialize an LLM client for chat completions.

        Args:
            model: The model identifier to use (provider/model slug).
            **default_params: Default decoding parameters (temperature, top_p, etc.) to use
                             for all completions unless overridden.
        """
        self.model = model
        self.command_context: Optional[str] = None  # Track which command is using this client
        self._enforce_citations: bool = False
        self._disable_tools: bool = False

        self.default_params = default_params
        self._client = None  # Will be created when needed

    # Add heartbeat messages so users see progress during lengthy LLM calls
    # The verification helpers already had their own heartbeat wrapper, but that
    # resulted in progress messages only during the verification stage.  By
    # moving the heartbeat decorator to the main `complete` method we ensure
    # that all long-running LLM invocations - including the initial content
    # generation used by commands such as `extractfacts` - emit "...still working,
    # please wait..." notifications.  Down-stream helpers that themselves call
    # `complete` therefore no longer need their own heartbeat wrappers.
    def _format_date_string(self):
        """Get current date formatted for prompt injection."""
        import pytz

        sydney_tz = pytz.timezone("Australia/Sydney")
        return datetime.now(sydney_tz).strftime("%B %d, %Y")

    def _prepare_messages_for_model(
        self, messages: List[Dict[str, str]]
    ) -> List[Dict[str, str]]:
        """Prepare messages based on model's system message support."""
        if not supports_system_messages(self.model):
            # For o1/o3 models - merge system into first user message
            return self._merge_system_into_user(messages)
        else:
            # For all other models - add base system prompts
            return self._add_base_system_prompts(messages)

    def _merge_system_into_user(
        self, messages: List[Dict[str, str]]
    ) -> List[Dict[str, str]]:
        """Merge system messages (and base prompts) into first user message for o1/o3 models."""
        system_messages = [msg for msg in messages if msg.get("role") == "system"]
        non_system_messages = [msg for msg in messages if msg.get("role") != "system"]

        # Combine any incoming system content (may be empty for user-only calls).
        system_content = "\n".join([msg.get("content", "") for msg in system_messages])
        if "Australian English" not in system_content:
            # Inject base prompts (Australian law, anti-injection) for both
            # explicit-system and user-only paths. The user-only case
            # previously slipped through unguarded.
            base_prompts = PROMPTS.get("base.australian_law") + "\n\n" + PROMPTS.get("base.anti_injection")
            system_content = f"{system_content}\n{base_prompts}" if system_content else base_prompts

        # Find first user message and prepend system content
        modified_messages = []
        for i, msg in enumerate(non_system_messages):
            if msg.get("role") == "user":
                content = f"{system_content}\n\n{msg.get('content', '')}"
                modified_messages.append({"role": "user", "content": content})
                modified_messages.extend(non_system_messages[i + 1 :])
                return modified_messages

        # No user message found - just return non-system messages
        return non_system_messages

    def _add_base_system_prompts(
        self, messages: List[Dict[str, str]]
    ) -> List[Dict[str, str]]:
        """Add base system prompts (Australian law, anti-injection, anti-hallucination) to system messages."""
        australian_law = PROMPTS.get("base.australian_law")
        anti_injection = PROMPTS.get("base.anti_injection")
        anti_hallucination = PROMPTS.get("base.anti_hallucination")
        if not australian_law:
            return messages

        # Combine base system prompts
        base_prompts = australian_law
        if anti_injection:
            base_prompts = f"{base_prompts}\n\n{anti_injection}"
        if anti_hallucination:
            base_prompts = f"{base_prompts}\n\n{anti_hallucination}"

        modified_messages = []
        injected = False
        for msg in messages:
            if msg.get("role") == "system":
                content = msg.get("content", "")
                # Only add if not already present
                if australian_law not in content:
                    content = f"{base_prompts}\n\n{content}"
                modified_messages.append({"role": "system", "content": content})
                injected = True
            else:
                modified_messages.append(msg)

        if not injected:
            # User-only (or assistant-only) input: prepend a system message
            # so base prompts apply even when callers omit a system entry.
            # CoVe used to ship user-only messages here, silently bypassing
            # the Australian-law and anti-injection guardrails.
            modified_messages.insert(0, {"role": "system", "content": base_prompts})

        return modified_messages

    def _add_date_instruction(
        self, messages: List[Dict[str, str]]
    ) -> List[Dict[str, str]]:
        """Add appropriate date instruction based on tool availability."""
        if getattr(self, "_disable_tools", False):
            # Tools disabled - inject date directly
            today_date = self._format_date_string()
            date_text = PROMPTS.get("base.date_fallback_instruction").format(
                date=today_date
            )
        else:
            # Tools enabled - use tool instruction
            date_text = PROMPTS.get("base.date_tool_instruction")

        # Add to first system or user message
        modified_messages = []
        date_added = False

        for msg in messages:
            if not date_added and msg.get("role") in ["system", "user"]:
                content = msg.get("content", "")
                content = f"{date_text}\n\n{content}"
                modified_messages.append({"role": msg["role"], "content": content})
                date_added = True
            else:
                modified_messages.append(msg)

        return modified_messages

    # The enclosing `complete` method now emits heartbeat updates, so we no
    # longer need a second heartbeat layer here. Retaining only the timing
    # decorator avoids duplicated progress messages.
    # Keep BOTH wrappers: @heartbeat keeps the connection alive during long LLM
    # calls (idle-timeout guard) and @timed records duration for the cost logs.
    @heartbeat()  # Uses heartbeat_interval from config.yaml
    @timed
    def complete(
        self,
        messages: List[Dict[str, str]],
        skip_citation_verification: bool = False,
        **overrides,
    ) -> Tuple[str, Dict[str, Any]]:
        """
        Run a single chat completion with the configured model.

        Args:
            messages: List of message dictionaries, each containing 'role' (system/user/assistant)
                     and 'content' (the message text).
            skip_citation_verification: If True, bypass the citation verification step.
            **overrides: Optional parameter overrides for this specific completion that will
                        take precedence over the default parameters.

        Returns:
            A tuple containing:
                - The generated text content (str)
                - The usage statistics dictionary (with prompt_tokens, completion_tokens, etc.)

        Raises:
            Exception: If the API call fails or returns an error.
        """
        # Step 1: Handle model-specific message formatting
        messages = self._prepare_messages_for_model(messages)

        # Step 2: Add date instruction (tool or direct based on disable_tools)
        messages = self._add_date_instruction(messages)

        # Merge default and override parameters
        params = {**self.default_params, **overrides}

        # All calls route through OpenRouter, which requires provider/model slugs.
        model_name = self.model

        # complete() can make several billed SDK calls internally (tool-fallback
        # follow-up, empty-response fallback). Record each one's usage (incl.
        # OpenRouter's actual cost + generation id) so the returned/logged figure
        # is the SUM of every paid call, not just the final response.
        billed_usages: List[Dict[str, Any]] = []

        def _billed_call(call_messages, call_params):
            resp = execute_api_call_with_retry(model_name, call_messages, call_params)
            billed_usages.append(extract_usage_data(resp))
            return resp

        try:
            # Filter parameters based on model capabilities
            filtered_params = get_model_parameters(self.model, params)

            # Check if tools should be disabled for this client
            if getattr(self, "_disable_tools", False):
                # Date has already been injected by _add_date_instruction at line 966
                logging.info(
                    f"Tools disabled for {self.model}, using date injection fallback"
                )

                # Log the prepared messages
                save_log(
                    f"llm_{self.model.replace('/', '_')}_messages",
                    {
                        "model": self.model,
                        "messages_sent": messages,  # Use already-prepared messages
                        "params": filtered_params,
                        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                        "tools_disabled": True,
                    },
                )

                # Call API without tools using prepared messages
                response = _billed_call(messages, filtered_params)
            else:
                # Add tool definitions for date handling
                tools = get_tool_definitions()

                # Tools are sent optimistically; the request is retried
                # without them on failure.
                filtered_params_with_tools = filtered_params.copy()
                filtered_params_with_tools["tools"] = tools
                # Let the model decide when to call tools (follows "MUST" instruction in prompt)

                # Log the final messages being sent to the API
                save_log(
                    f"llm_{self.model.replace('/', '_')}_messages",
                    {
                        "model": self.model,
                        "messages_sent": messages,
                        "params": filtered_params_with_tools,
                        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                    },
                )

                # Use ChatCompletion API with retry logic - try with tools first
                try:
                    response = _billed_call(messages, filtered_params_with_tools)

                    # Check if response is empty (some models don't support forced tool calls)
                    if (
                        hasattr(response, "choices")
                        and response.choices
                        and hasattr(response.choices[0], "message")
                        and not response.choices[0].message.content
                        and not getattr(response.choices[0].message, "tool_calls", None)
                    ):
                        # Empty response - model doesn't support forced tools
                        # Fall back to regular call without tools
                        logging.info(
                            f"Model {model_name} returned empty with forced tools, falling back"
                        )
                        response = _billed_call(messages, filtered_params)
                except Exception as e:
                    # If tools aren't supported, fall back to regular call
                    if "tools" in str(e).lower() or "tool_choice" in str(e).lower():
                        logging.info(
                            f"Model {model_name} doesn't support tools, falling back"
                        )

                        # Replace tool instruction with direct date injection in messages
                        fallback_messages = []
                        today_date = self._format_date_string()
                        date_fallback = PROMPTS.get(
                            "base.date_fallback_instruction"
                        ).format(date=today_date)
                        tool_instruction = PROMPTS.get("base.date_tool_instruction")

                        for msg in messages:
                            if msg.get("role") in [
                                "system",
                                "user",
                            ] and tool_instruction in msg.get("content", ""):
                                # Replace tool instruction with date fallback
                                new_content = msg["content"].replace(
                                    tool_instruction, date_fallback
                                )
                                fallback_messages.append(
                                    {"role": msg["role"], "content": new_content}
                                )
                            else:
                                fallback_messages.append(msg)

                        # Log the actual fallback request being sent so the
                        # audit trail reflects what the model received. The
                        # earlier save_log entry recorded the original
                        # tool-bearing messages and params, which differ.
                        save_log(
                            f"llm_{self.model.replace('/', '_')}_messages",
                            {
                                "model": self.model,
                                "messages_sent": fallback_messages,
                                "params": filtered_params,
                                "fallback": True,
                                "fallback_reason": (
                                    "tools not supported - "
                                    "switched to date-fallback messages"
                                ),
                                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
                            },
                        )
                        response = _billed_call(fallback_messages, filtered_params)
                    else:
                        raise

            # Check for errors in the response
            if (
                hasattr(response, "choices")
                and response.choices
                and hasattr(response.choices[0], "error")
                and response.choices[0].error
            ):
                error_info = response.choices[0].error
                error_msg = error_info.get("message", "Unknown API error")
                raise Exception(f"API Error: {error_msg}")

            # Check for error finish_reason
            if (
                hasattr(response, "choices")
                and response.choices
                and hasattr(response.choices[0], "finish_reason")
                and response.choices[0].finish_reason == "error"
            ):
                # Try to get error details
                if hasattr(response.choices[0], "error"):
                    error_info = response.choices[0].error
                    error_msg = error_info.get("message", "Unknown API error")
                    raise Exception(f"API request failed: {error_msg}")
                else:
                    raise Exception(
                        "API request failed with error finish_reason but no error details"
                    )

            # Surface length-truncated completions as errors. Returning the
            # partial content as if it were a normal response lets callers act
            # on a half-finished legal draft / verdict / answer.
            if (
                hasattr(response, "choices")
                and response.choices
                and hasattr(response.choices[0], "finish_reason")
                and response.choices[0].finish_reason == "length"
            ):
                completion_tokens = None
                try:
                    completion_tokens = getattr(response.usage, "completion_tokens", None)
                except Exception:
                    pass
                raise Exception(
                    f"Model {self.model} returned a truncated completion "
                    f"(finish_reason='length', completion_tokens={completion_tokens}). "
                    "Increase max_tokens / output budget or shorten the prompt."
                )

            # Surface refusals as errors. Anthropic returns a refusal as HTTP
            # 200 with stop_reason "refusal"; OpenRouter normalises
            # finish_reason to stop/length/tool_calls/content_filter/error and
            # keeps the provider's value in native_finish_reason. Without this
            # check an empty or partial refusal is returned as a normal answer.
            if hasattr(response, "choices") and response.choices:
                choice = response.choices[0]
                finish_reason = getattr(choice, "finish_reason", None)
                native_finish_reason = getattr(choice, "native_finish_reason", None)
                if finish_reason == "content_filter" or native_finish_reason == "refusal":
                    raise Exception(
                        f"Model {self.model} declined to respond "
                        f"(finish_reason={finish_reason!r}, "
                        f"native_finish_reason={native_finish_reason!r}). "
                        "Rephrase the request or use another model for this command."
                    )

            # Validate response structure before accessing
            if not response:
                raise Exception("Empty response from API")

            if not hasattr(response, "choices") or not response.choices:
                # Log the actual response for debugging
                logging.error(f"Invalid API response structure: {response}")
                error_msg = "API response missing 'choices' field"
                if hasattr(response, "error") and response.error:
                    if hasattr(response.error, "get"):
                        error_msg = f"API error: {response.error.get('message', 'Unknown error')}"
                    else:
                        error_msg = f"API error: {response.error}"
                raise Exception(error_msg)

            if not hasattr(response.choices[0], "message"):
                raise Exception(f"Invalid choice structure: {response.choices[0]}")

            # Check if the response contains tool calls
            if (
                hasattr(response.choices[0].message, "tool_calls")
                and response.choices[0].message.tool_calls
            ):
                # Handle tool calls - wrap in try/except for test compatibility
                try:
                    tool_calls = response.choices[0].message.tool_calls

                    for tool_call in tool_calls:
                        tool_name = tool_call.function.name
                        # Execute the tool (we know it's the now() function)
                        tool_result = execute_tool(tool_name)

                        # Format the tool response for the model
                        tool_message = format_tool_response(tool_name, tool_result)

                        # Add tool response to messages for follow-up
                        messages.append(response.choices[0].message.model_dump())
                        messages.append(
                            {
                                "role": "tool",
                                "tool_call_id": tool_call.id,
                                "content": tool_message,
                            }
                        )

                    # Make a follow-up call with the tool results
                    # This time without forcing tool use
                    filtered_params_followup = filtered_params.copy()
                    response = _billed_call(messages, filtered_params_followup)
                except (TypeError, AttributeError):
                    # In tests or if tool_calls is not properly formed, skip tool handling
                    logging.debug(
                        "Tool calls not available or malformed, skipping tool handling"
                    )

            # Content comes from the final response; usage is the SUM across every
            # billed SDK call this complete() made (initial + any fallback /
            # tool-call follow-up), so the cost/tokens are not undercounted.
            content, _final_usage = extract_content_and_usage(response)
            usage = merge_usage(*billed_usages) or _final_usage
        finally:
            # No cleanup needed with client instances
            pass

        if not skip_citation_verification:
            # Citation verification workflow
            try:
                content, verification_issues = process_citation_verification(
                    content=content, client_instance=self, skip_verification=False
                )

            except CitationVerificationError as e:
                # Strict mode failed - attempt retry with enhanced prompt
                try:
                    content, retry_usage, retry_issues = handle_citation_retry(
                        error=e,
                        model=self.model,
                        model_name=model_name,
                        messages=messages,
                        params=params,
                        validate_func=self.validate_and_verify_citations,
                    )
                    # The retry is another billed call - add it, don't discard
                    # the usage/cost of the calls already made.
                    usage = merge_usage(usage, retry_usage)

                    # Display success message for fully verified retries
                    if not retry_issues:
                        try:
                            all_verified_msg = PROMPTS.get(
                                "warnings.all_citations_verified"
                            )
                        except (KeyError, ValueError):
                            all_verified_msg = success_message(
                                "Retry successful: All citations verified"
                            )
                        print(all_verified_msg)

                except CitationVerificationError as retry_error:
                    # Both attempts failed - this is a critical error
                    handle_retry_failure(retry_error)
                finally:
                    # No cleanup needed with client instances
                    pass

        # Normalize usage data so it can be safely serialized.
        usage_obj: Any = usage
        usage_asdict = getattr(usage_obj, "_asdict", None)
        usage_to_dict = getattr(usage_obj, "to_dict", None)
        if callable(usage_asdict):
            normalized_usage: Any = usage_asdict()
        elif callable(usage_to_dict):
            normalized_usage = usage_to_dict()
        else:
            normalized_usage = usage_obj

        if isinstance(normalized_usage, dict):
            usage_dict: Dict[str, Any] = normalized_usage
        else:
            usage_dict = {"raw": str(normalized_usage)}

        # Log the LLM call with optional CoVe stage identification
        log_tag = f"llm_{self.model.replace('/', '_')}"
        command_context = getattr(self, "command_context", None)

        # Use specific log tag for CoVe stages
        if command_context and "cove" in command_context:
            log_tag = f"{command_context}_{self.model.replace('/', '_')}"

        save_log(
            log_tag,
            {
                "method": "complete",
                "model": self.model,
                "command_context": command_context,
                "messages": messages,
                "params": {**self.default_params, **overrides},
                "response": content,
                "usage": usage_dict,
                "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
            },
        )

        return content, usage_dict
