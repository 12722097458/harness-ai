import math
from collections.abc import Sequence
from dataclasses import dataclass

from ...llm.types import Message, ModelClientError


@dataclass(frozen=True)
class ContextBudget:
    input_tokens: int
    requested_output_tokens: int
    output_tokens: int
    context_window: int

    @property
    def reserved_tokens(self) -> int:
        return self.input_tokens + self.output_tokens

    @property
    def clamped(self) -> bool:
        return self.output_tokens < self.requested_output_tokens


def estimate_text_tokens(text: str) -> int:
    if not text:
        return 0
    return max(1, math.ceil(len(text) / 4))


def estimate_messages_tokens(messages: Sequence[Message]) -> int:
    return sum(4 + estimate_text_tokens(message.content) for message in messages)


def plan_context(
    messages: Sequence[Message],
    *,
    requested_output_tokens: int,
    context_window: int,
) -> ContextBudget:
    input_tokens = estimate_messages_tokens(messages)
    available_output = context_window - input_tokens
    if available_output <= 0:
        raise ModelClientError(
            f"input tokens exceed context window: input={input_tokens} window={context_window}"
        )
    return ContextBudget(
        input_tokens=input_tokens,
        requested_output_tokens=requested_output_tokens,
        output_tokens=min(requested_output_tokens, available_output),
        context_window=context_window,
    )
