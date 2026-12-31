import inspect
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from ..llm.types import ToolDefinition


@dataclass(frozen=True)
class Tool:
    name: str
    description: str
    parameters: dict[str, Any]
    call: Callable[..., Any]

    def definition(self) -> ToolDefinition:
        return ToolDefinition(
            name=self.name,
            description=self.description,
            parameters=self.parameters,
        )

    async def execute(self, arguments: dict[str, Any]) -> Any:
        result = self.call(**arguments)
        if inspect.isawaitable(result):
            return await result
        return result

    def execute_sync(self, arguments: dict[str, Any]) -> Any:
        result = self.call(**arguments)
        if inspect.isawaitable(result):
            raise RuntimeError("async tools are not supported in lesson 7")
        return result
