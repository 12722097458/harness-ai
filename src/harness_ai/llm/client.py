import os
from dataclasses import dataclass
from collections.abc import Sequence

from ..observability.model_trace import ModelTrace
from .providers.anthropic import AnthropicClient
from .providers.openai_chat import OpenAIChatClient
from .providers.openai_responses import OpenAIResponsesClient
from .transport import UrlLibJsonTransport
from .types import Message, ModelClientError, ModelResponse, ToolDefinition


class ModelClient:
    """Small stable interface shared by provider-specific clients."""

    def __init__(self, provider_client: object, trace: ModelTrace | None = None) -> None:
        self._provider_client = provider_client
        self.trace = trace

    def complete(
        self,
        messages: Sequence[Message],
        *,
        max_tokens: int = 512,
        tools: Sequence[ToolDefinition] = (),
    ) -> ModelResponse:
        complete = getattr(self._provider_client, "complete", None)
        if complete is None:
            raise ModelClientError("provider client does not implement complete()")
        if self.trace:
            self.trace.begin()
        try:
            response = complete(messages, max_tokens=max_tokens, tools=tools)
        except Exception as exc:
            if self.trace:
                self.trace.finish(None, error=type(exc).__name__)
            raise
        if self.trace:
            self.trace.finish(response)
        return response


@dataclass(frozen=True)
class ModelConfig:
    provider: str
    api_key: str
    base_url: str
    model: str

    @classmethod
    def from_env(cls) -> "ModelConfig":
        provider = os.getenv("HARNESS_PROVIDER", "").strip().lower()
        if not provider:
            raise ModelClientError("HARNESS_PROVIDER is required")
        api_key = os.getenv("HARNESS_API_KEY", "").strip()
        base_url = os.getenv("HARNESS_BASE_URL", "").strip()
        model = os.getenv("HARNESS_MODEL", "").strip()
        missing = [name for name, value in (("HARNESS_API_KEY", api_key), ("HARNESS_BASE_URL", base_url), ("HARNESS_MODEL", model)) if not value]
        if missing:
            raise ModelClientError(f"missing configuration: {', '.join(missing)}")
        if provider not in {"openai_chat", "openai_responses", "anthropic"}:
            raise ModelClientError(f"unsupported provider: {provider}")
        return cls(provider=provider, api_key=api_key, base_url=base_url, model=model)


def create_model_client(config: ModelConfig | None = None, *, trace_session: str | None = None) -> ModelClient:
    config = config or ModelConfig.from_env()
    trace = ModelTrace(trace_session, config.provider, config.model) if trace_session else None
    provider = {
        "openai_chat": OpenAIChatClient,
        "openai_responses": OpenAIResponsesClient,
        "anthropic": AnthropicClient,
    }[config.provider]
    return ModelClient(provider(
        api_key=config.api_key, base_url=config.base_url, model=config.model,
        transport=UrlLibJsonTransport(trace=trace),
    ), trace)
