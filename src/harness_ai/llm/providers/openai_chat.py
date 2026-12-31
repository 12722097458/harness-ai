import json
from collections.abc import Sequence

from ..transport import JsonTransport
from ..types import Message, ModelClientError, ModelResponse, ToolCall, ToolDefinition, Usage


class OpenAIChatClient:
    def __init__(self, *, api_key: str, base_url: str, model: str, transport: JsonTransport) -> None:
        self._api_key = api_key
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._transport = transport

    def complete(self, messages: Sequence[Message], *, max_tokens: int = 512, tools: Sequence[ToolDefinition] = ()) -> ModelResponse:
        body = {
            "model": self._model,
            "messages": _to_messages(messages),
            "max_tokens": max_tokens,
        }
        if tools:
            body["tools"] = [
                {
                    "type": "function",
                    "function": {
                        "name": tool.name,
                        "description": tool.description,
                        "parameters": tool.parameters,
                    },
                }
                for tool in tools
            ]
        payload = self._post(body)
        choice = _choice(payload)
        text = _text(choice)
        tool_calls = _tool_calls(choice)
        if not text and not tool_calls:
            raise ModelClientError(
                f"OpenAI Chat response contained no text; finish_reason={choice.get('finish_reason')}"
            )
        usage = payload.get("usage") or {}
        return ModelResponse(
            text=text,
            model=str(payload.get("model", self._model)),
            provider="openai_chat",
            stop_reason=choice.get("finish_reason"),
            tool_calls=tuple(tool_calls),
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


def _to_messages(messages: Sequence[Message]) -> list[dict]:
    result = []
    for message in messages:
        if message.role == "tool":
            result.append({
                "role": "tool",
                "tool_call_id": message.tool_call_id,
                "content": message.content,
            })
        elif message.tool_call_id and message.tool_name:
            result.append({
                "role": "assistant",
                "content": None,
                "tool_calls": [{
                    "id": message.tool_call_id,
                    "type": "function",
                    "function": {
                        "name": message.tool_name,
                        "arguments": json.dumps(message.tool_arguments or {}, ensure_ascii=False),
                    },
                }],
            })
        else:
            result.append(message.as_dict())
    return result


def _tool_calls(choice: dict) -> list[ToolCall]:
    calls = []
    message = choice.get("message") or {}
    for item in message.get("tool_calls", []) if isinstance(message, dict) else []:
        if not isinstance(item, dict):
            continue
        function = item.get("function") or {}
        try:
            arguments = json.loads(function.get("arguments", "{}"))
        except json.JSONDecodeError as exc:
            raise ModelClientError("OpenAI Chat tool arguments were invalid JSON") from exc
        if not isinstance(arguments, dict):
            raise ModelClientError("OpenAI Chat tool arguments were not an object")
        calls.append(ToolCall(id=str(item["id"]), name=str(function["name"]), arguments=arguments))
    return calls


def _cached_tokens(usage: dict) -> int | None:
    details = usage.get("prompt_tokens_details") or {}
    return _int_or_none(details.get("cached_tokens", usage.get("cached_tokens")))


def _int_or_none(value: object) -> int | None:
    return int(value) if isinstance(value, (int, float)) else None
