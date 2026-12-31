from collections.abc import Sequence

from ..transport import JsonTransport
from ..types import Message, ModelClientError, ModelResponse, ToolCall, ToolDefinition, Usage


class AnthropicClient:
    def __init__(self, *, api_key: str, base_url: str, model: str, transport: JsonTransport) -> None:
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._transport = transport

    def complete(self, messages: Sequence[Message], *, max_tokens: int = 512, tools: Sequence[ToolDefinition] = ()) -> ModelResponse:
        system = [message.content for message in messages if message.role == "system"]
        conversation = _to_messages(messages)
        body = {
            "model": self._model,
            "max_tokens": max_tokens,
            "messages": conversation,
        }
        if system:
            body["system"] = "\n\n".join(system)
        if tools:
            body["tools"] = [
                {
                    "name": tool.name,
                    "description": tool.description,
                    "input_schema": tool.parameters,
                }
                for tool in tools
            ]
        payload = self._post(body)
        text = _extract_text(payload)
        tool_calls = _tool_calls(payload)
        if not text and not tool_calls:
            keys = ", ".join(sorted(payload.keys()))
            stop_reason = payload.get("stop_reason")
            raise ModelClientError(
                f"Anthropic response contained no text content block; stop_reason={stop_reason}; keys={keys}"
            )
        usage = payload.get("usage") or {}
        input_tokens = _int_or_none(usage.get("input_tokens"))
        output_tokens = _int_or_none(usage.get("output_tokens"))
        return ModelResponse(
            text=str(text),
            model=str(payload.get("model", self._model)),
            provider="anthropic",
            stop_reason=payload.get("stop_reason"),
            tool_calls=tuple(tool_calls),
            usage=Usage(
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                total_tokens=(input_tokens + output_tokens) if input_tokens is not None and output_tokens is not None else None,
                cached_tokens=_int_or_none(usage.get("cache_read_input_tokens")),
            ),
        )

    def _post(self, body: dict[str, object]) -> dict:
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
        return payload


def _extract_text(payload: dict) -> str:
    content = payload.get("content")
    if isinstance(content, str):
        return content
    if not isinstance(content, list):
        return ""
    return "".join(
        block.get("text", "")
        for block in content
        if isinstance(block, dict) and block.get("type") == "text"
    )


def _to_messages(messages: Sequence[Message]) -> list[dict]:
    result = []
    for message in messages:
        if message.role == "tool":
            result.append({
                "role": "user",
                "content": [{
                    "type": "tool_result",
                    "tool_use_id": message.tool_call_id,
                    "content": message.content,
                }],
            })
        elif message.tool_call_id and message.tool_name:
            result.append({
                "role": "assistant",
                "content": [{
                    "type": "tool_use",
                    "id": message.tool_call_id,
                    "name": message.tool_name,
                    "input": message.tool_arguments or {},
                }],
            })
        else:
            result.append(message.as_dict())
    return result


def _tool_calls(payload: dict) -> list[ToolCall]:
    calls = []
    for block in payload.get("content", []) or []:
        if not isinstance(block, dict) or block.get("type") != "tool_use":
            continue
        arguments = block.get("input", {})
        if not isinstance(arguments, dict):
            raise ModelClientError("Anthropic tool input was not an object")
        calls.append(ToolCall(id=str(block["id"]), name=str(block["name"]), arguments=arguments))
    return calls


def _int_or_none(value: object) -> int | None:
    return int(value) if isinstance(value, (int, float)) else None
