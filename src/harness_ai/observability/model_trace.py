"""一次提问一个目录，每步分别记录请求、供应商响应和标准化响应。"""

import json
import re
from dataclasses import asdict
from time import perf_counter
from uuid import uuid4

from ..llm.types import ModelResponse, Usage
from ..llm.usage import parse_usage
from ..state.paths import PROJECT_ROOT, trace_dir
from .logging import get_logger


SECRET = re.compile(
    r"(?i)\b(?:[\w-]*api[_ -]?key|authorization|cookie|password|[\w-]*secret|(?:access_|refresh_)?token)\b"
)
VALUE = re.compile(r"(?i)\b(?:Bearer\s+[\w./+=-]+|sk-[\w-]{8,}|eyJ[\w-]+\.[\w-]+\.[\w-]+)")
PRIVATE_FIELDS = {
    "reasoning", "reasoning_content", "reasoning_details", "reasoning_text",
    "thinking", "redacted_thinking", "encrypted_content", "signature",
}


def _redact(value):
    if isinstance(value, dict):
        # Responses 可公开摘要，Anthropic 的 thinking 块只保留类型。
        if value.get("type") == "reasoning":
            value = {k: v for k, v in value.items() if k in ("id", "type", "status", "summary")}
        elif value.get("type") in ("thinking", "redacted_thinking", "reasoning_text"):
            return {"type": value["type"]}
        return {
            k: "[已隐藏]" if SECRET.search(k) or k.lower() in PRIVATE_FIELDS else _redact(v)
            for k, v in value.items()
        }
    if isinstance(value, list):
        return [_redact(v) for v in value]
    if isinstance(value, str):
        # 工具参数有时是嵌套在字符串中的 JSON。
        if SECRET.search(value) and re.search(r"[:=：]|\bBearer\s", value, re.I):
            return "[已隐藏敏感文本]"
        return VALUE.sub("[已隐藏]", value)
    return value


def _summary(payload: dict) -> str | None:
    """只读取明确的摘要字段，跳过 thinking、reasoning_content 和加密块。"""
    parts = []
    for item in payload.get("output") or []:
        if isinstance(item, dict) and item.get("type") == "reasoning":
            for block in item.get("summary") or []:
                if isinstance(block, dict) and block.get("type") == "summary_text":
                    parts.append(block.get("text"))
    for choice in payload.get("choices") or []:
        if isinstance(choice, dict) and isinstance(choice.get("message"), dict):
            parts.append(choice["message"].get("reasoning_summary"))
    parts.append(payload.get("reasoning_summary"))
    return "\n".join(p for p in parts if isinstance(p, str) and p.strip()) or None


class ModelTrace:
    def __init__(self, session_id: str, provider: str, model: str) -> None:
        self.provider = provider
        self.model = model
        self.path = trace_dir(session_id) / uuid4().hex
        self.steps: list[dict] = []
        self.saved = True
        get_logger(__name__).info("trace_start run=%s provider=%s", self.path.name, provider)

    def _write(self, name: str, data: dict) -> str | None:
        try:
            folder = PROJECT_ROOT / self.path
            folder.mkdir(parents=True, exist_ok=True)
            (folder / name).write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
            return name
        except (OSError, UnicodeError) as exc:
            self.saved = False
            get_logger(__name__).warning("trace_write_failed file=%s error=%s", name, type(exc).__name__)
            return None

    def begin(self) -> None:
        self.number = len(self.steps) + 1
        self.tools = []
        self.raw_usage = None
        self.raw_response_file = None
        self.reasoning_summary = None
        self.started = perf_counter()

    def request(self, body: dict) -> None:
        self.tools = [tool.get("function", tool)["name"] for tool in body.get("tools", [])]
        self._write(f"step_{self.number:02}_request.json", _redact(body))

    def observe(self, payload: dict) -> None:
        self.raw_response_file = self._write(f"step_{self.number:02}_raw_response.json", _redact(payload))
        # 即使供应商只返回用量、没有可用文本，仍然保留这次消耗。
        self.raw_usage = payload.get("usage")
        self.reasoning_summary = _redact(_summary(payload))

    def finish(self, response: ModelResponse | None, error: str | None = None) -> None:
        usage = response.usage if response else parse_usage(self.provider, {"usage": self.raw_usage})
        cached = usage.cached_tokens
        step = {
            "step": self.number,
            "raw_response_file": self.raw_response_file,
            "elapsed_ms": round((perf_counter() - self.started) * 1000),
            "visible_tools": self.tools,
            "requested_tools": _redact([call.name for call in response.tool_calls]) if response else [],
            "stop_reason": response.stop_reason if response else None,
            "reasoning_summary": self.reasoning_summary,
            "usage": asdict(usage),
            "cache_hit": cached > 0 if cached is not None else None,
            "error": error,
        }
        output = {
            "text": response.text if response else None,
            "tool_calls": [asdict(call) for call in response.tool_calls] if response else [],
        }
        step["response_file"] = self._write(f"step_{self.number:02}_response.json", {**step, **_redact(output)})
        self.steps.append(step)
        self._write("summary.json", self.report())

    def report(self) -> dict:
        totals = {}
        for key in asdict(Usage()):
            values = [s["usage"][key] for s in self.steps]
            totals[key] = sum(values) if values and None not in values else None
        return {
            "path": self.path.as_posix(), "saved": self.saved,
            "provider": self.provider, "model": self.model,
            "steps": self.steps, "usage": totals,
        }
