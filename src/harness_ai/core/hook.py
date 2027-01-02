"""同步执行工具前置检查，合并顺序为 deny > ask > allow。"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from typing import Literal

from pydantic import BaseModel

from ..observability.logging import get_logger


logger = get_logger(__name__)


@dataclass(frozen=True)
class PreToolUseInput:
    tool_name: str
    input: BaseModel


@dataclass(frozen=True)
class PreResult:
    decision: Literal["allow", "ask", "deny"]
    reason: str = ""
    checks: tuple[str, ...] = ()


PreHook = Callable[[PreToolUseInput], PreResult]


def run_pre(ctx: PreToolUseInput, hooks: Sequence[PreHook]) -> PreResult:
    final = PreResult("allow")
    checks = []
    for hook in hooks:
        try:
            result = hook(ctx)
            if not isinstance(result, PreResult) or result.decision not in ("allow", "ask", "deny"):
                raise ValueError("invalid pre hook result")
        except Exception as exc:
            logger.warning("pre_hook_failed tool=%s error=%s", ctx.tool_name, type(exc).__name__)
            result = PreResult("ask", "权限检查失败，需要人工确认。")
        name = getattr(hook, "__name__", type(hook).__name__)
        checks.append(f"{name}={result.decision}")
        if result.decision == "deny":
            final = result
            break
        if result.decision == "ask":
            final = result
    logger.info("pre_hook tool=%s checks=%s decision=%s", ctx.tool_name, checks, final.decision)
    return replace(final, checks=tuple(checks))
