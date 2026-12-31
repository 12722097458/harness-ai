from collections.abc import Sequence

from ..transport import JsonTransport
from ..types import Message, ModelClientError, ModelResponse, Usage
from ._budget import expanded_output_budget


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
        payload = self._post(body)
        choice = _choice(payload)
        text = _text(choice)
        retry_budget = expanded_output_budget(max_tokens)
        if not text and choice.get("finish_reason") in {"length", "max_tokens"} and retry_budget:
            body["max_tokens"] = retry_budget
            payload = self._post(body)
            choice = _choice(payload)
            text = _text(choice)
        if not text:
            raise ModelClientError(
                f"OpenAI Chat response contained no text; finish_reason={choice.get('finish_reason')}"
            )
        usage = payload.get("usage") or {}
        return ModelResponse(
            text=text,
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

    def _post(self, body: dict[str, object]) -> dict:
        return self._transport.post(
            f"{self._base_url}/chat/completions",
            {"Authorization": f"Bearer {self._api_key}"},
            body,
        )


def _choice(payload: dict) -> dict:
    try:
        choice = payload["choices"][0]
    except (KeyError, IndexError, TypeError) as exc:
        raise ModelClientError("OpenAI Chat response did not contain choices[0]") from exc
    if not isinstance(choice, dict):
        raise ModelClientError("OpenAI Chat response choice was not an object")
    return choice


def _text(choice: dict) -> str:
    message = choice.get("message") or {}
    content = message.get("content") if isinstance(message, dict) else None
    return content if isinstance(content, str) else ""


def _cached_tokens(usage: dict) -> int | None:
    details = usage.get("prompt_tokens_details") or {}
    return _int_or_none(details.get("cached_tokens", usage.get("cached_tokens")))


def _int_or_none(value: object) -> int | None:
    return int(value) if isinstance(value, (int, float)) else None
