"""只分发本轮模型可见的工具。"""

from dataclasses import replace

from pydantic import ValidationError

from ..llm.types import ToolCall
from ..observability.logging import get_logger
from ..permission.rules import PRE_HOOKS
from ..tools.registry import ToolRegistry
from .hook import PreHook, PreToolUseInput, run_pre
from .tool import ToolResult


logger = get_logger(__name__)


class ToolDispatcher:
    def __init__(self, registry: ToolRegistry, pre_hooks: tuple[PreHook, ...] = PRE_HOOKS) -> None:
        self.registry = registry
        self.pre_hooks = pre_hooks

    def dispatch(self, call: ToolCall, visible: set[str]) -> ToolResult:
        tool = self.registry.get(call.name)
        if tool is None:
            return ToolResult(f"未知工具 {call.name}，请检查工具名。", code="TOOL_NOT_FOUND")
        if call.name not in visible:
            return ToolResult(f"请先用 load_tools 加载 {call.name}，下一步再调用。", code="TOOL_NOT_LOADED")

        try:
            validated = tool.input_schema.model_validate(call.arguments)
        except ValidationError as exc:
            problems = []
            for error in exc.errors(include_input=False):
                field = ".".join(map(str, error["loc"])) or "arguments"
                problems.append(f"{field}: {error['msg']}")
            return ToolResult("请修正参数后重试。" + "；".join(problems), code="INVALID_TOOL_INPUT")

        try:
            prepared = validated
            if tool.input_prepare:
                prepared = tool.input_prepare(validated)
                prepared = tool.input_schema.model_validate(prepared)
            arguments = prepared.model_dump()
        except Exception as exc:
            logger.warning("tool_prepare_failed name=%s error=%s", call.name, type(exc).__name__)
            return ToolResult("参数预处理失败，工具未执行。", code="TOOL_PREPARE_FAILED")

        ctx = PreToolUseInput(tool.name, prepared, tool.permission_level)
        pre = run_pre(ctx, self.pre_hooks)
        if pre.decision != "allow":
            if pre.decision == "deny":
                code = "TOOL_PERMISSION_DENIED"
                reason = pre.reason
            else:
                code = "TOOL_APPROVAL_REQUIRED"
                reason = pre.reason + "当前版本尚未开放审批。"
            return ToolResult(f"{reason}工具未执行，请说明原因并停止重试。", code=code, pre=pre)

        logger.info("tool_call name=%s arguments=%s", tool.name, arguments)
        try:
            value = tool.execute_sync(arguments)
            result = value if isinstance(value, ToolResult) else ToolResult(str(value))
        except Exception as exc:
            logger.warning("tool_execution_failed name=%s error=%s", call.name, type(exc).__name__)
            result = ToolResult("工具执行失败，请检查参数或说明失败原因。", code="TOOL_EXECUTION_FAILED")
        return replace(result, executed_arguments=arguments, pre=pre)
