"""工具等级给出默认决定，参数规则可以进一步限制本次调用。"""

from ..core.hook import PreResult, PreToolUseInput
from ..tools.basic import RepeatTextInput


ASK_ABOVE = 20
DENY_ABOVE = 100


def check_permission_level(ctx: PreToolUseInput) -> PreResult:
    if ctx.permission_level == "Lv4":
        return PreResult("ask", "Lv4 每次都需要本人确认。")
    if ctx.permission_level == "Lv3":
        return PreResult("ask", "Lv3 默认需要审批。")
    return PreResult("allow")


def confirm_long_output(ctx: PreToolUseInput) -> PreResult:
    if isinstance(ctx.input, RepeatTextInput) and ctx.input.output_length > ASK_ABOVE:
        return PreResult("ask", f"预计输出 {ctx.input.output_length} 个字符，超过 {ASK_ABOVE}，需要确认。")
    return PreResult("allow")


def deny_oversized_output(ctx: PreToolUseInput) -> PreResult:
    if isinstance(ctx.input, RepeatTextInput) and ctx.input.output_length > DENY_ABOVE:
        return PreResult("deny", f"预计输出 {ctx.input.output_length} 个字符，超过硬上限 {DENY_ABOVE}。")
    return PreResult("allow")


PRE_HOOKS = (check_permission_level, confirm_long_output, deny_oversized_output)
