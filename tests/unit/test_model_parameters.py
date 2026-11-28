"""
Tests for model parameter handling functions.

Tests cover:
- get_model_family function for identifying model families
- get_model_parameters function for filtering parameters
- Parameter restrictions for different model families
"""

from litassist.llm.parameter_handler import (
    convert_thinking_effort,
    get_model_family,
    get_model_parameters,
    supports_system_messages,
)


class TestGetModelFamily:
    """Test the get_model_family function."""

    def test_openai_reasoning_models(self):
        """Test identification of OpenAI reasoning models."""
        # Pattern matches "openai/o" followed by digits
        assert get_model_family("openai/o1-preview") == "openai_reasoning"
        assert get_model_family("openai/o3-pro") == "openai_reasoning"

        # Without provider prefix, won't match
        assert get_model_family("o3-pro") == "default"

    def test_claude_models(self):
        """Test identification of Claude models."""
        # Opus 4.7 / 4.8 are reasoning models that dropped sampling params and
        # gained the extended effort scale; each gets its own family.
        assert get_model_family("anthropic/claude-opus-4.7") == "claude_opus_4_7"
        assert get_model_family("anthropic/claude-opus-4.8") == "claude_opus_4_8"

        # Claude 5.x (opus/sonnet/haiku/fable) accepts no sampling params either
        # and shares the Opus 4.8 family. A 4.x id must not be caught by the 5.x
        # arm of that pattern.
        for model in (
            "anthropic/claude-sonnet-5",
            "anthropic/claude-sonnet-5.5",
            "anthropic/claude-opus-5.5",
            "anthropic/claude-haiku-5.5",
            "anthropic/claude-fable-5.2",
        ):
            assert get_model_family(model) == "claude_opus_4_8", model
        assert get_model_family("anthropic/claude-haiku-4.5") != "claude_opus_4_8"

        # Other Claude 4.x (older opus, all sonnet-4.x) still honour sampling but
        # reject temperature+top_p together. Cover both arms of the (opus-4|sonnet-4)
        # alternation.
        assert get_model_family("anthropic/claude-opus-4.1") == "claude4_sampling"
        assert get_model_family("anthropic/claude-sonnet-4.6") == "claude4_sampling"

        # Claude 3 and other models are standard anthropic
        assert get_model_family("anthropic/claude-3-opus") == "anthropic"

        # Without provider prefix, won't match
        assert get_model_family("claude-3-opus") == "default"

    def test_openai_standard_models(self):
        """Test identification of standard OpenAI models."""
        # Pattern matches "openai/gpt" or "openai/chatgpt"
        assert get_model_family("openai/gpt-4") == "openai_standard"
        assert get_model_family("openai/chatgpt") == "openai_standard"

        # Without provider prefix, won't match
        assert get_model_family("gpt-4") == "default"

    def test_gpt55_family_covers_later_gpt_models(self):
        """GPT-5.6+ and GPT-6.x share the gpt5.5 family, not openai_standard."""
        for model in (
            "openai/gpt-5.5",
            "openai/gpt-5.6-sol",
            "openai/gpt-6-sol",
            "openai/gpt-6.1-terra",
            "openai/gpt-6.2-sol",
            "openai/gpt-6.2-astra-pro",
        ):
            assert get_model_family(model) == "gpt5.5", model
        # Earlier GPT-5 point releases keep their own families.
        assert get_model_family("openai/gpt-5.1") == "gpt5.1"
        assert get_model_family("openai/gpt-5") == "gpt5"

    def test_google_models(self):
        """Test identification of Google models."""
        # Pattern matches "google/gemini", "google/palm", or "google/bard"
        assert get_model_family("google/gemini-pro") == "google"
        assert get_model_family("google/palm-2") == "google"
        assert get_model_family("google/bard") == "google"

        # Without provider prefix, won't match
        assert get_model_family("gemini-pro") == "default"

    def test_grok_models(self):
        """Test identification of Grok models."""
        # Pattern matches "x-ai/grok"
        assert get_model_family("x-ai/grok-3") == "xai"

        # Without provider prefix, won't match
        assert get_model_family("grok-3") == "default"

    def test_other_models(self):
        """Test default handling of other models."""
        assert get_model_family("unknown-model") == "default"
        assert get_model_family("meta/llama-2") == "meta"
        assert get_model_family("mistral/mistral-7b") == "mistral"


class TestGetModelParameters:
    """Test the get_model_parameters function."""

    def test_o3_pro_parameter_filtering(self):
        """Test that o3-pro only accepts specific parameters."""
        requested = {
            "temperature": 0.7,
            "top_p": 0.95,
            "max_tokens": 4096,
            "max_completion_tokens": 8192,
            "thinking_effort": "high",  # Use thinking_effort instead
            "presence_penalty": 0.1,
            "frequency_penalty": 0.1,
        }

        filtered = get_model_parameters("openai/o3-pro", requested)

        # Should only keep allowed parameters
        assert "temperature" not in filtered
        assert "top_p" not in filtered
        assert "max_tokens" not in filtered  # o3-pro uses max_completion_tokens
        assert "presence_penalty" not in filtered
        assert "frequency_penalty" not in filtered

        # Should keep these
        assert filtered["max_completion_tokens"] == 8192
        # Should have reasoning object for OpenRouter
        assert "reasoning" in filtered
        assert filtered["reasoning"] == {"effort": "high"}

    def test_o1_preview_parameter_filtering(self):
        """Test that o1-preview only accepts specific parameters."""
        requested = {
            "temperature": 0.7,
            "top_p": 0.95,
            "max_tokens": 4096,
            "max_completion_tokens": 8192,
            "presence_penalty": 0.1,
        }

        # o1-preview without provider prefix uses default profile
        filtered = get_model_parameters("o1-preview", requested)
        assert filtered == {"temperature": 0.7, "top_p": 0.95, "max_tokens": 4096}

        # With proper prefix, uses openai_reasoning profile
        filtered = get_model_parameters("openai/o1-preview", requested)
        assert "temperature" not in filtered
        assert "top_p" not in filtered
        assert "max_tokens" not in filtered  # Transformed to max_completion_tokens
        assert "presence_penalty" not in filtered
        assert filtered["max_completion_tokens"] == 8192

    def test_standard_model_parameters(self):
        """Test that standard models accept all common parameters."""
        requested = {
            "temperature": 0.7,
            "top_p": 0.95,
            "max_tokens": 4096,
            "presence_penalty": 0.1,
            "frequency_penalty": 0.1,
            "stop": ["\n\n"],
            "seed": 42,
        }

        # Test with GPT-4 (with proper prefix)
        filtered = get_model_parameters("openai/gpt-4", requested)
        assert filtered == requested  # openai_standard supports all these

        # Test without prefix (uses default profile)
        filtered = get_model_parameters("gpt-4", requested)
        assert filtered == {
            "temperature": 0.7,
            "top_p": 0.95,
            "max_tokens": 4096,
            "stop": ["\n\n"],
        }

        # Test with Claude (anthropic profile)
        filtered = get_model_parameters("anthropic/claude-3-opus", requested)
        # anthropic doesn't support all OpenAI params
        assert "temperature" in filtered
        assert "max_tokens" in filtered
        assert "seed" not in filtered  # Not in anthropic allowed list
        assert "presence_penalty" not in filtered

        # Test with Gemini (google profile)
        filtered = get_model_parameters("google/gemini-pro", requested)
        assert "temperature" in filtered
        assert (
            "max_tokens" in filtered
        )  # No transformation needed with v1.x - OpenRouter handles this
        assert "seed" not in filtered  # Not in google allowed list

    def test_reasoning_effort_validation(self):
        """Test thinking_effort parameter conversion to reasoning object."""
        # Valid values - thinking_effort converts to reasoning object
        for value in ["low", "medium", "high"]:
            filtered = get_model_parameters("openai/o3-pro", {"thinking_effort": value})
            assert "reasoning" in filtered
            assert filtered["reasoning"] == {"effort": value}

        # Test direct reasoning object (when not using thinking_effort)
        filtered = get_model_parameters(
            "openai/o3-pro", {"reasoning": {"effort": "high"}}
        )
        assert "reasoning" in filtered
        assert filtered["reasoning"] == {"effort": "high"}

        # Non-reasoning models should ignore this parameter
        filtered = get_model_parameters("openai/gpt-4", {"thinking_effort": "high"})
        assert "reasoning" not in filtered
        assert "reasoning_effort" not in filtered

    def test_max_tokens_vs_max_completion_tokens(self):
        """Test handling of max_tokens vs max_completion_tokens."""
        # For o3-pro, max_tokens should be ignored
        filtered = get_model_parameters("openai/o3-pro", {"max_tokens": 4096})
        assert "max_tokens" not in filtered

        # But max_completion_tokens should be kept
        filtered = get_model_parameters(
            "openai/o3-pro", {"max_completion_tokens": 4096}
        )
        assert filtered["max_completion_tokens"] == 4096

        # For standard models, max_tokens should be kept
        filtered = get_model_parameters("gpt-4", {"max_tokens": 4096})
        assert filtered["max_tokens"] == 4096

        # And max_completion_tokens should be ignored
        filtered = get_model_parameters("gpt-4", {"max_completion_tokens": 4096})
        assert "max_completion_tokens" not in filtered

    def test_none_parameters(self):
        """Test handling of None values in parameters."""
        requested = {"temperature": None, "max_tokens": 4096, "reasoning_effort": None}

        filtered = get_model_parameters("openai/o3-pro", requested)
        # None values should be filtered out
        assert "temperature" not in filtered
        assert "reasoning_effort" not in filtered
        assert "max_tokens" not in filtered

class TestClaude4ParameterHandling:
    """Sampling-parameter and effort handling for Claude 4.x models.

    Opus 4.7+ removed temperature/top_p/top_k (non-default values 400). All
    Claude 4.x (since 4.1) reject temperature and top_p specified together.
    Opus 4.7/4.8 added the extended effort scale low..high..xhigh (the universal
    "max" maps to xhigh; OpenRouter's reasoning.effort enum has no "max" tier).
    """

    def test_opus_47_strips_sampling(self):
        filtered = get_model_parameters(
            "anthropic/claude-opus-4.7",
            {"temperature": 0.7, "top_p": 0.95, "top_k": 40, "max_tokens": 1000},
        )
        assert "temperature" not in filtered
        assert "top_p" not in filtered
        assert "top_k" not in filtered
        assert filtered["max_tokens"] == 1000

    def test_opus_48_strips_sampling(self):
        filtered = get_model_parameters(
            "anthropic/claude-opus-4.8", {"temperature": 0.7, "top_p": 0.95}
        )
        assert "temperature" not in filtered
        assert "top_p" not in filtered

    def test_sonnet_drops_top_p_when_both_present(self):
        # Anthropic rejects temperature and top_p together; keep temperature.
        filtered = get_model_parameters(
            "anthropic/claude-sonnet-4.6", {"temperature": 0, "top_p": 0.15}
        )
        assert filtered["temperature"] == 0
        assert "top_p" not in filtered

    def test_sonnet_keeps_top_p_when_alone(self):
        filtered = get_model_parameters(
            "anthropic/claude-sonnet-4.6", {"top_p": 0.5}
        )
        assert filtered["top_p"] == 0.5
        assert "temperature" not in filtered

    def test_opus_48_caps_effort_at_xhigh(self):
        # OpenRouter's reasoning.effort enum tops out at xhigh (no "max" tier), so
        # the universal "max" must map to xhigh; sending "max" returns HTTP 400.
        assert convert_thinking_effort("xhigh", "anthropic/claude-opus-4.8") == {
            "reasoning": {"effort": "xhigh"}
        }
        assert convert_thinking_effort("max", "anthropic/claude-opus-4.8") == {
            "reasoning": {"effort": "xhigh"}
        }

    def test_sonnet_effort_caps_at_high(self):
        # Sonnet 4.x has no xhigh/max effort; both cap to high.
        assert convert_thinking_effort("max", "anthropic/claude-sonnet-4.6") == {
            "reasoning": {"effort": "high"}
        }
        assert convert_thinking_effort("xhigh", "anthropic/claude-sonnet-4.6") == {
            "reasoning": {"effort": "high"}
        }

    def test_claude5_strips_sampling_keeps_effort_and_verbosity(self):
        # Claude 5.x lists no temperature/top_p/top_k; under the generic
        # `anthropic` profile both sampling params were forwarded together and
        # effort was capped at high.
        filtered = get_model_parameters(
            "anthropic/claude-sonnet-5.5",
            {
                "temperature": 0,
                "top_p": 0.15,
                "top_k": 40,
                "thinking_effort": "max",
                "verbosity": "high",
            },
        )
        assert filtered == {"reasoning": {"effort": "xhigh"}, "verbosity": "high"}


class TestRecentModelParameterMapping:
    """Parameter/effort handling for GPT-5+, o3, Grok 4.x and Gemini.

    Covers recent provider changes: GPT-5.5 added the xhigh effort tier; o3
    reasoning models accept no sampling or verbosity; Grok 4.20 dropped
    verbosity and the penalty params (sampling stays); Gemini keeps temperature
    and top_p.
    """

    def test_gpt55_supports_xhigh(self):
        assert convert_thinking_effort("xhigh", "openai/gpt-5.5") == {
            "reasoning": {"effort": "xhigh"}
        }
        # GPT-5's top tier is xhigh, so the universal "max" maps there.
        assert convert_thinking_effort("max", "openai/gpt-5.5") == {
            "reasoning": {"effort": "xhigh"}
        }

    def test_gpt6_keeps_reasoning_and_strips_sampling(self):
        # Under openai_standard a GPT-6 id lost its reasoning effort entirely
        # (no effort map for that family) and had temperature/top_p forwarded.
        filtered = get_model_parameters(
            "openai/gpt-6.2-sol",
            {
                "temperature": 0.2,
                "top_p": 0.3,
                "thinking_effort": "max",
                "verbosity": "high",
            },
        )
        assert filtered == {"reasoning": {"effort": "xhigh"}, "verbosity": "high"}

    def test_gpt51_caps_at_high(self):
        # Only GPT-5.5 exposes xhigh; older GPT-5 variants cap to high.
        assert convert_thinking_effort("xhigh", "openai/gpt-5.1") == {
            "reasoning": {"effort": "high"}
        }
        assert convert_thinking_effort("max", "openai/gpt-5.1") == {
            "reasoning": {"effort": "high"}
        }

    def test_o3_strips_sampling_and_verbosity(self):
        filtered = get_model_parameters(
            "openai/o3-pro",
            {"temperature": 0.7, "top_p": 0.95, "verbosity": "high", "thinking_effort": "high"},
        )
        assert "temperature" not in filtered
        assert "top_p" not in filtered
        assert "verbosity" not in filtered
        assert filtered["reasoning"] == {"effort": "high"}

    def test_grok_keeps_sampling_and_reasoning_drops_verbosity(self):
        filtered = get_model_parameters(
            "x-ai/grok-4.20",
            {
                "temperature": 0.8,
                "top_p": 0.95,
                "verbosity": "high",
                "frequency_penalty": 0.5,
                "thinking_effort": "high",
            },
        )
        assert filtered["temperature"] == 0.8
        assert filtered["top_p"] == 0.95
        assert "verbosity" not in filtered
        assert "frequency_penalty" not in filtered
        assert filtered["reasoning"] == {"effort": "high"}

    def test_supports_system_messages(self):
        # o-series reasoning models do not accept system messages; everything
        # else (incl. the default profile) does. Gates message-array
        # construction.
        assert supports_system_messages("openai/o3-pro") is False
        assert supports_system_messages("openai/o1-preview") is False
        assert supports_system_messages("anthropic/claude-opus-4.7") is True
        assert supports_system_messages("openai/gpt-5.5") is True
        assert supports_system_messages("google/gemini-3.5-flash") is True
        assert supports_system_messages("unknown/model") is True

    def test_gemini_keeps_sampling_drops_verbosity(self):
        # Gemini honours temperature/top_p but does not accept verbosity (the
        # lookup configs set it); it must be dropped, not forwarded.
        filtered = get_model_parameters(
            "google/gemini-3.5-flash",
            {"temperature": 0.2, "top_p": 0.4, "verbosity": "low"},
        )
        assert filtered["temperature"] == 0.2
        assert filtered["top_p"] == 0.4
        assert "verbosity" not in filtered

    def test_direct_reasoning_effort_capped_for_o3(self):
        # A directly-passed reasoning.effort must be normalised to a tier the
        # model accepts, not forwarded raw.
        filtered = get_model_parameters(
            "openai/o3-pro", {"reasoning": {"effort": "max"}}
        )
        assert filtered["reasoning"] == {"effort": "high"}

    def test_direct_reasoning_effort_xhigh_for_gpt55(self):
        filtered = get_model_parameters(
            "openai/gpt-5.5", {"reasoning": {"effort": "max"}}
        )
        assert filtered["reasoning"] == {"effort": "xhigh"}

    def test_direct_reasoning_effort_capped_for_sonnet(self):
        filtered = get_model_parameters(
            "anthropic/claude-sonnet-4.6", {"reasoning": {"effort": "xhigh"}}
        )
        assert filtered["reasoning"] == {"effort": "high"}

    def test_direct_reasoning_none_drops_reasoning(self):
        filtered = get_model_parameters(
            "openai/o3-pro", {"reasoning": {"effort": "none"}}
        )
        assert "reasoning" not in filtered

    def test_direct_reasoning_null_effort_does_not_enable_medium(self):
        # reasoning={"effort": None} means no effort requested; it must not be
        # coerced into medium reasoning by the effort_map default.
        filtered = get_model_parameters(
            "anthropic/claude-sonnet-4.6", {"reasoning": {"effort": None}}
        )
        assert "reasoning" not in filtered
