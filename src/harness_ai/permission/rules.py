"""用重复文本的输出长度演示确认阈值和硬红线。"""

from ..core.hook import PreResult, PreToolUseInput
from ..tools.basic import RepeatTextInput


ASK_ABOVE = 20
DENY_ABOVE = 100


def confirm_long_output(ctx: PreToolUseInput) -> PreResult:
    if isinstance(ctx.input, RepeatTextInput) and ctx.input.output_length > ASK_ABOVE:
        return PreResult("ask", f"预计输出 {ctx.input.output_length} 个字符，超过 {ASK_ABOVE}，需要确认。")
    return PreResult("allow")


def deny_oversized_output(ctx: PreToolUseInput) -> PreResult:
    if isinstance(ctx.input, RepeatTextInput) and ctx.input.output_length > DENY_ABOVE:
        return PreResult("deny", f"预计输出 {ctx.input.output_length} 个字符，超过硬上限 {DENY_ABOVE}。")
    return PreResult("allow")


PRE_HOOKS = (confirm_long_output, deny_oversized_output)
