"""
Comprehensive tests for LLM integration functionality.

Tests cover error handling.
All tests run offline using mocked dependencies.

Reasoning-trace extraction (extract_reasoning_trace) is covered, more
thoroughly, in test_utils_comprehensive.py.
"""

import pytest
from unittest.mock import patch, MagicMock

from litassist.llm.factory import LLMClient


class TestErrorHandling:
    """Test error handling in LLM operations."""

    @patch("litassist.llm.api_handlers.get_openai_client")
    @patch("litassist.config.CONFIG")
    def test_empty_response_handling(self, mock_config, mock_get_client):
        """Test handling of empty API responses."""
        # Setup proper CONFIG values
        mock_config.llm_model = "openai/gpt-4o"
        mock_config.api_key = "test-key"
        mock_config.or_base = "https://openrouter.ai/api/v1"
        mock_config.or_key = "test-key"

        # Mock the OpenAI client to return empty response
        mock_client = MagicMock()
        mock_get_client.return_value = mock_client
        mock_client.chat.completions.create.return_value = None

        client = LLMClient("openai/gpt-4o")
        messages = [{"role": "user", "content": "Test"}]

        with pytest.raises(Exception) as exc_info:
            client.complete(messages, skip_citation_verification=True)

        assert "Empty response" in str(exc_info.value)
