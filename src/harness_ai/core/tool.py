import inspect
import json
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any, get_args

from pydantic import BaseModel, ConfigDict

from ..llm.types import ToolDefinition
from .hook import PermissionLevel, PreResult


class StrictToolInput(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", revalidate_instances="always")


@dataclass(frozen=True)
class ToolResult:
    content: str
    code: str | None = None
    loaded_tools: tuple[str, ...] = ()
    executed_arguments: dict[str, Any] | None = None
    pre: PreResult | None = None

    def for_model(self) -> str:
        if self.code:
            return json.dumps({"code": self.code, "error": self.content}, ensure_ascii=False)
        return self.content


@dataclass(frozen=True)
class Tool[InputT: StrictToolInput]:
    name: str
    description: str
    input_schema: type[InputT]
    call: Callable[..., Any]
    input_prepare: Callable[[InputT], InputT] | None = None
    permission_level: PermissionLevel = field(kw_only=True)

    def __post_init__(self) -> None:
        if self.permission_level not in get_args(PermissionLevel):
            raise ValueError(f"invalid permission level for {self.name}: {self.permission_level}")

    @property
    def parameters(self) -> dict[str, Any]:
        return self.input_schema.model_json_schema()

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
