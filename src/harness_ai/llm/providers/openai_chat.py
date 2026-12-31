from collections.abc import Sequence

from ..transport import JsonTransport
from ..types import Message, ModelClientError, ModelResponse, Usage


class OpenAIChatClient:
    def __init__(self, *, api_key: str, base_url: str, model: str, transport: JsonTransport) -> None:
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._transport = transport

    def complete(self, messages: Sequence[Message], *, max_tokens: int = 512) -> ModelResponse:
        body = {
            "model": self._model,
            "messages": [message.as_dict() for message in messages],
            "max_tokens": max_tokens,
        }
        payload = self._transport.post(
            f"{self._base_url}/chat/completions",
            {"Authorization": f"Bearer {self._api_key}"},
            body,
        )
        try:
            choice = payload["choices"][0]
            text = choice["message"]["content"]
        except (KeyError, IndexError, TypeError) as exc:
            raise ModelClientError("OpenAI Chat response did not contain choices[0].message.content") from exc
        usage = payload.get("usage") or {}
        return ModelResponse(
            text=str(text),
            model=str(payload.get("model", self._model)),
            provider="openai_chat",
            stop_reason=choice.get("finish_reason"),
            usage=Usage(
                input_tokens=_int_or_none(usage.get("prompt_tokens")),
                output_tokens=_int_or_none(usage.get("completion_tokens")),
                total_tokens=_int_or_none(usage.get("total_tokens")),
                cached_tokens=_cached_tokens(usage),
            ),
        )


def _cached_tokens(usage: dict) -> int | None:
    details = usage.get("prompt_tokens_details") or {}
    return _int_or_none(details.get("cached_tokens", usage.get("cached_tokens")))


def _int_or_none(value: object) -> int | None:
    return int(value) if isinstance(value, (int, float)) else None
