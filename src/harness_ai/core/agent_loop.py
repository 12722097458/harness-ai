from dataclasses import dataclass
from collections.abc import Sequence

from ..llm.client import ModelClient
from ..llm.types import Message, ModelResponse
from ..observability.logging import get_logger
from .context.token_estimation import ContextBudget, plan_context
from .tool import Tool


CONTINUE_STOP_REASONS = {"length", "max_tokens"}
CONTINUE_PROMPT = "请继续完成上一条回答，不要重复已经输出的内容。"


@dataclass(frozen=True)
class AgentRun:
    response: ModelResponse
    steps: int
    truncated: bool = False
    context_budget: ContextBudget | None = None
    tool_calls: tuple[str, ...] = ()


class AgentLoop:
    def __init__(self, client: ModelClient) -> None:
        self._client = client
        self._logger = get_logger("harness_ai.core.agent_loop")

    def run(
        self,
        messages: Sequence[Message],
        *,
        max_tokens: int = 512,
        max_steps: int = 4,
        context_window: int = 4096,
        tools: Sequence[Tool] = (),
    ) -> AgentRun:
        history = list(messages)
        last_response: ModelResponse | None = None
        last_text_response: ModelResponse | None = None
        last_budget: ContextBudget | None = None
        used_tools: list[str] = []
        self._logger.info("agent_start messages=%s max_steps=%s", len(history), max_steps)
        for step in range(1, max_steps + 1):
            budget = plan_context(
                history,
                requested_output_tokens=max_tokens,
                context_window=context_window,
            )
            last_budget = budget
            self._logger.info(
                "context_budget input=%s output=%s window=%s clamped=%s",
                budget.input_tokens,
                budget.output_tokens,
                budget.context_window,
                budget.clamped,
            )
            response = self._client.complete(
                history,
                max_tokens=budget.output_tokens,
                tools=[tool.definition() for tool in tools],
            )
            self._logger.info("agent_step step=%s stop_reason=%s", step, response.stop_reason or "-")
            last_response = response
            if response.text.strip():
                last_text_response = response
            if response.stop_reason not in CONTINUE_STOP_REASONS:
                if response.tool_calls:
                    for tool_call in response.tool_calls:
                        tool = next((item for item in tools if item.name == tool_call.name), None)
                        if tool is None:
                            raise RuntimeError(f"unknown tool: {tool_call.name}")
                        used_tools.append(tool.name)
                        self._logger.info("tool_call name=%s arguments=%s", tool.name, tool_call.arguments)
                        history.append(Message(
                            role="assistant",
                            content="",
                            tool_call_id=tool_call.id,
                            tool_name=tool_call.name,
                            tool_arguments=tool_call.arguments,
                        ))
                        result = tool.execute_sync(tool_call.arguments)
                        self._logger.info("tool_result name=%s result=%s", tool.name, result)
                        history.append(Message(
                            role="tool",
                            content=str(result),
                            tool_call_id=tool_call.id,
                        ))
                    continue
                history.append(Message(role="assistant", content=response.text))
                self._logger.info("agent_finish steps=%s truncated=false", step)
                return AgentRun(
                    response=response,
                    steps=step,
                    context_budget=budget,
                    tool_calls=tuple(used_tools),
                )
            history.append(Message(role="assistant", content=response.text))
            if step < max_steps:
                history.append(Message(role="user", content=CONTINUE_PROMPT))
        final_response = last_text_response or last_response
        if final_response is None:
            raise RuntimeError("agent loop completed without a model response")
        self._logger.warning("agent_finish steps=%s truncated=true", max_steps)
        return AgentRun(
            response=final_response,
            steps=max_steps,
            truncated=True,
            context_budget=last_budget,
            tool_calls=tuple(used_tools),
        )
