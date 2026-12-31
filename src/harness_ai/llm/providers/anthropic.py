from collections.abc import Sequence

from ..transport import JsonTransport
from ..types import Message, ModelClientError, ModelResponse, Usage


class AnthropicClient:
    def __init__(self, *, api_key: str, base_url: str, model: str, transport: JsonTransport) -> None:
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._transport = transport

    def complete(self, messages: Sequence[Message], *, max_tokens: int = 512) -> ModelResponse:
        system = [message.content for message in messages if message.role == "system"]
        conversation = [message.as_dict() for message in messages if message.role != "system"]
        body = {
            "model": self._model,
            "max_tokens": max_tokens,
            "messages": conversation,
        }
        if system:
            body["system"] = "\n\n".join(system)
        payload = self._transport.post(
            f"{self._base_url}/v1/messages",
            {
                "x-api-key": self._api_key,
                "anthropic-version": "2023-06-01",
            },
            body,
        )
        if payload.get("error"):
            error = payload["error"]
            detail = error.get("message") if isinstance(error, dict) else str(error)
            raise ModelClientError(f"Anthropic provider error: {detail}")
        try:
            content = payload["content"]
            if isinstance(content, str):
                text = content
            else:
                text = "".join(
                    block.get("text", "")
                    for block in content
                    if isinstance(block, dict) and block.get("type") == "text"
                )
                if not text:
                    raise ValueError("no text content block")
        except (KeyError, IndexError, StopIteration, TypeError) as exc:
            raise ModelClientError("Anthropic response did not contain a text content block") from exc
        except ValueError as exc:
            keys = ", ".join(sorted(payload.keys()))
            raise ModelClientError(f"Anthropic response contained no text content block; keys={keys}") from exc
        usage = payload.get("usage") or {}
        input_tokens = _int_or_none(usage.get("input_tokens"))
        output_tokens = _int_or_none(usage.get("output_tokens"))
        return ModelResponse(
            text=str(text),
            model=str(payload.get("model", self._model)),
            provider="anthropic",
            usage=Usage(
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                total_tokens=(input_tokens + output_tokens) if input_tokens is not None and output_tokens is not None else None,
                cached_tokens=_int_or_none(usage.get("cache_read_input_tokens")),
            ),
        )


def _int_or_none(value: object) -> int | None:
    return int(value) if isinstance(value, (int, float)) else None
