from typing import Any

from harness_ai.client import ModelClient
from harness_ai.providers.anthropic import AnthropicClient
from harness_ai.providers.openai import OpenAIClient
from harness_ai.types import Message


class FakeTransport:
    def __init__(self, response: dict[str, Any]) -> None:
        self.response = response
        self.calls: list[tuple[str, dict[str, str], dict[str, Any]]] = []

    def post(self, url: str, headers: dict[str, str], body: dict[str, Any]) -> dict[str, Any]:
        self.calls.append((url, headers, body))
        return self.response


def test_openai_adapter_returns_common_response() -> None:
    transport = FakeTransport({
        "model": "gpt-test",
        "choices": [{"message": {"content": "hello"}}],
        "usage": {"prompt_tokens": 3, "completion_tokens": 2, "total_tokens": 5, "prompt_tokens_details": {"cached_tokens": 1}},
    })
    client = ModelClient(OpenAIClient(api_key="secret", base_url="https://example.test/v1", model="gpt-test", transport=transport))
    response = client.complete([Message("user", "hi")])
    assert response.text == "hello"
    assert response.provider == "openai"
    assert response.usage.cached_tokens == 1
    assert transport.calls[0][0] == "https://example.test/v1/chat/completions"


def test_anthropic_adapter_moves_system_message() -> None:
    transport = FakeTransport({
        "model": "claude-test",
        "content": [{"type": "text", "text": "hello"}],
        "usage": {"input_tokens": 3, "output_tokens": 2, "cache_read_input_tokens": 1},
    })
    client = ModelClient(AnthropicClient(api_key="secret", base_url="https://example.test", model="claude-test", transport=transport))
    response = client.complete([Message("system", "be concise"), Message("user", "hi")])
    assert response.text == "hello"
    assert response.provider == "anthropic"
    assert response.usage.total_tokens == 5
    assert transport.calls[0][0] == "https://example.test/v1/messages"
    assert transport.calls[0][2]["system"] == "be concise"
