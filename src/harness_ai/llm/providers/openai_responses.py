import json
from collections.abc import Sequence

from ..transport import JsonTransport
from ..types import Message, ModelClientError, ModelResponse, ToolCall, ToolDefinition, Usage


class OpenAIResponsesClient:
    """Adapter for the OpenAI Responses API."""

    def __init__(self, *, api_key: str, base_url: str, model: str, transport: JsonTransport) -> None:
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._transport = transport

    def complete(
        self,
        messages: Sequence[Message],
        *,
        max_tokens: int = 512,
        tools: Sequence[ToolDefinition] = (),
    ) -> ModelResponse:
        instructions = [message.content for message in messages if message.role == "system"]
        input_items = _to_input_items(messages)
        body: dict[str, object] = {
            "model": self._model,
            "input": input_items,
            "max_output_tokens": max_tokens,
        }
        if instructions:
            body["instructions"] = "\n\n".join(instructions)
        if tools:
            body["tools"] = [
                {
                    "type": "function",
                    "name": tool.name,
                    "description": tool.description,
                    "parameters": tool.parameters,
                }
                for tool in tools
            ]
        payload = self._post(body)
        text = _output_text(payload)
        tool_calls = _tool_calls(payload)
        if not text and not tool_calls:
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
            tool_calls=tuple(tool_calls),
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


def _to_input_items(messages: Sequence[Message]) -> list[dict]:
    items = []
    for message in messages:
        if message.role == "tool":
            items.append({
                "type": "function_call_output",
                "call_id": message.tool_call_id,
                "output": message.content,
            })
        elif message.tool_call_id and message.tool_name:
            items.append({
                "type": "function_call",
                "call_id": message.tool_call_id,
                "name": message.tool_name,
                "arguments": json.dumps(message.tool_arguments or {}, ensure_ascii=False),
            })
        else:
            items.append(message.as_dict())
    return items


def _tool_calls(payload: dict) -> list[ToolCall]:
    calls = []
    for item in payload.get("output", []) or []:
        if not isinstance(item, dict) or item.get("type") != "function_call":
            continue
        try:
            arguments = json.loads(item.get("arguments", "{}"))
        except json.JSONDecodeError as exc:
            raise ModelClientError("OpenAI Responses tool arguments were invalid JSON") from exc
        if not isinstance(arguments, dict):
            raise ModelClientError("OpenAI Responses tool arguments were not an object")
        calls.append(ToolCall(id=str(item["call_id"]), name=str(item["name"]), arguments=arguments))
    return calls


def _cached_tokens(usage: dict) -> int | None:
    details = usage.get("input_tokens_details") or {}
    return _int_or_none(details.get("cached_tokens"))


def _int_or_none(value: object) -> int | None:
    return int(value) if isinstance(value, (int, float)) else None
