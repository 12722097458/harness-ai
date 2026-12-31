from dataclasses import dataclass
from collections.abc import Sequence

from ..llm.client import ModelClient
from ..llm.types import Message, ModelResponse


CONTINUE_STOP_REASONS = {"length", "max_tokens"}
CONTINUE_PROMPT = "请继续完成上一条回答，不要重复已经输出的内容。"


@dataclass(frozen=True)
class AgentRun:
    response: ModelResponse
    steps: int
    truncated: bool = False


class AgentLoop:
    def __init__(self, client: ModelClient) -> None:
        self._client = client

    def run(
        self,
        messages: Sequence[Message],
        *,
        max_tokens: int = 512,
        max_steps: int = 4,
    ) -> AgentRun:
        history = list(messages)
        last_response: ModelResponse | None = None
        last_text_response: ModelResponse | None = None
        for step in range(1, max_steps + 1):
            response = self._client.complete(history, max_tokens=max_tokens)
            last_response = response
            if response.text.strip():
                last_text_response = response
            history.append(Message(role="assistant", content=response.text))
            if response.stop_reason not in CONTINUE_STOP_REASONS:
                return AgentRun(response=response, steps=step)
            if step < max_steps:
                history.append(Message(role="user", content=CONTINUE_PROMPT))
        final_response = last_text_response or last_response
        if final_response is None:
            raise RuntimeError("agent loop completed without a model response")
        return AgentRun(response=final_response, steps=max_steps, truncated=True)
