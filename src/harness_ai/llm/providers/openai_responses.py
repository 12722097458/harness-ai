from collections.abc import Sequence

from ..transport import JsonTransport
from ..types import Message, ModelClientError, ModelResponse, Usage
from ._budget import expanded_output_budget


class OpenAIResponsesClient:
    """Adapter for the OpenAI Responses API."""

    def __init__(self, *, api_key: str, base_url: str, model: str, transport: JsonTransport) -> None:
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._transport = transport

    def complete(self, messages: Sequence[Message], *, max_tokens: int = 512) -> ModelResponse:
        instructions = [message.content for message in messages if message.role == "system"]
        input_items = [message.as_dict() for message in messages if message.role != "system"]
        body: dict[str, object] = {
            "model": self._model,
            "input": input_items,
            "max_output_tokens": max_tokens,
        }
        if instructions:
            body["instructions"] = "\n\n".join(instructions)
        payload = self._post(body)
        text = _output_text(payload)
        retry_budget = expanded_output_budget(max_tokens)
        if not text and _budget_exhausted(payload) and retry_budget:
            body["max_output_tokens"] = retry_budget
            payload = self._post(body)
            text = _output_text(payload)
        if not text:
            keys = ", ".join(sorted(payload.keys()))
            raise ModelClientError(f"OpenAI Responses response contained no text; keys={keys}")
        usage = payload.get("usage") or {}
        if not isinstance(usage, dict):
            usage = {}
        incomplete = payload.get("incomplete_details") or {}
        stop_reason = incomplete.get("reason") if isinstance(incomplete, dict) else None
        if not stop_reason and payload.get("status") == "completed":
            stop_reason = "completed"
        return ModelResponse(
            text=text,
            model=str(payload.get("model", self._model)),
            provider="openai_responses",
            stop_reason=stop_reason,
            usage=Usage(
                input_tokens=_int_or_none(usage.get("input_tokens")),
                output_tokens=_int_or_none(usage.get("output_tokens")),
                total_tokens=_int_or_none(usage.get("total_tokens")),
                cached_tokens=_cached_tokens(usage),
            ),
        )

    def _post(self, body: dict[str, object]) -> dict:
        return self._transport.post(
            f"{self._base_url}/responses",
            {"Authorization": f"Bearer {self._api_key}"},
            body,
        )


def _output_text(payload: dict) -> str:
    direct = payload.get("output_text")
    if isinstance(direct, str) and direct:
        return direct
    output = payload.get("output")
    if not isinstance(output, list):
        return ""
    return "".join(
        block.get("text", "")
        for item in output
        if isinstance(item, dict) and item.get("type") == "message"
        for block in item.get("content", [])
        if isinstance(block, dict) and block.get("type") == "output_text"
    )


def _budget_exhausted(payload: dict) -> bool:
    details = payload.get("incomplete_details") or {}
    reason = details.get("reason") if isinstance(details, dict) else None
    return payload.get("status") == "incomplete" and reason in {"max_output_tokens", "max_tokens"}


def _cached_tokens(usage: dict) -> int | None:
    details = usage.get("input_tokens_details") or {}
    return _int_or_none(details.get("cached_tokens"))


def _int_or_none(value: object) -> int | None:
    return int(value) if isinstance(value, (int, float)) else None
