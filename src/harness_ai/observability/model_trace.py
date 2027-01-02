"""一次提问一个目录，每步保留请求体、供应商响应和标准化响应。"""

import json
from dataclasses import asdict
from time import perf_counter
from uuid import uuid4

from ..core.tool import ToolResult
from ..llm.types import ModelResponse, ToolCall, Usage
from ..llm.usage import parse_usage
from ..state.paths import PROJECT_ROOT, trace_dir
from .logging import get_logger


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

    def _write(self, name: str, data: bytes | dict | list) -> str | None:
        try:
            target = PROJECT_ROOT / self.path / name
            target.parent.mkdir(parents=True, exist_ok=True)
            if not isinstance(data, bytes):
                data = json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8")
            target.write_bytes(data)
            return name
        except (OSError, UnicodeError) as exc:
            self.saved = False
            get_logger(__name__).warning("trace_write_failed file=%s error=%s", name, type(exc).__name__)
            return None

    def begin(self) -> None:
        self.number = len(self.steps) + 1
        self.tools = []
        self.raw_usage = None
        self.raw_request_file = None
        self.request_file = None
        self.raw_response_file = None
        self.reasoning_summary = None
        self.started = perf_counter()

    def request(self, body: dict, raw: bytes) -> None:
        self.tools = [tool.get("function", tool)["name"] for tool in body.get("tools", [])]
        self.raw_request_file = self._write(f"raw/step_{self.number:02}_raw_request.json", raw)
        self.request_file = self._write(f"step_{self.number:02}_request.json", body)

    def raw_response(self, payload: bytes | dict | list) -> None:
        self.raw_response_file = self._write(f"raw/step_{self.number:02}_raw_response.json", payload)

    def observe(self, payload: dict) -> None:
        # 即使供应商只返回用量、没有可用文本，仍然保留这次消耗。
        self.raw_usage = payload.get("usage")
        self.reasoning_summary = _summary(payload)

    def finish(self, response: ModelResponse | None, error: str | None = None) -> None:
        usage = response.usage if response else parse_usage(self.provider, {"usage": self.raw_usage})
        cached = usage.cached_tokens
        step = {
            "step": self.number,
            "raw_request_file": self.raw_request_file,
            "request_file": self.request_file,
            "raw_response_file": self.raw_response_file,
            "elapsed_ms": round((perf_counter() - self.started) * 1000),
            "visible_tools": self.tools,
            "requested_tools": [call.name for call in response.tool_calls] if response else [],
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
        step["response_file"] = self._write(f"step_{self.number:02}_response.json", {**step, **output})
        self.steps.append(step)
        self._write("summary.json", self.report())

    def record_tool(self, call: ToolCall, result: ToolResult) -> None:
        self.steps[-1].setdefault("dispatches", []).append({
            "call_id": call.id,
            "name": call.name,
            "arguments": call.arguments,
            "pre": asdict(result.pre) if result.pre is not None else None,
            "executed_arguments": result.executed_arguments,
            "code": result.code,
            "result": result.content,
        })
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
