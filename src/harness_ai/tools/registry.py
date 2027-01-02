from collections.abc import Iterable

from pydantic import Field, field_validator

from ..core.tool import StrictToolInput, Tool, ToolResult
from ..llm.types import ToolDefinition
from .basic import (
    ADD_TOOL, MULTIPLY_TOOL, REPEAT_TEXT_LV3_TOOL, REPEAT_TEXT_LV4_TOOL, REPEAT_TEXT_TOOL, SUBTRACT_TOOL,
)


LOAD_TOOLS_NAME = "load_tools"
RESIDENT_TOOL_NAMES = frozenset({LOAD_TOOLS_NAME})


class LoadToolsInput(StrictToolInput):
    names: list[str] = Field(min_length=1, description="需要加载的工具名，可以一次填写多个")

    @field_validator("names")
    @classmethod
    def check_names(cls, names: list[str]) -> list[str]:
        if any(not name.strip() for name in names):
            raise ValueError("工具名不能为空或纯空格")
        return names


def prepare_names(data: LoadToolsInput) -> LoadToolsInput:
    names = [name.strip() for name in data.names]
    return LoadToolsInput(names=list(dict.fromkeys(names)))


class ToolRegistry:
    def __init__(self, tools: Iterable[Tool] = ()) -> None:
        self._tools: dict[str, Tool] = {}
        for tool in tools:
            self.register(tool)

    def register(self, tool: Tool) -> None:
        if tool.name in self._tools:
            raise ValueError(f"duplicate tool: {tool.name}")
        self._tools[tool.name] = tool

    def get(self, name: str) -> Tool | None:
        return self._tools.get(name)

    def all(self) -> tuple[Tool, ...]:
        return tuple(self._tools.values())

    def definitions(self) -> tuple[ToolDefinition, ...]:
        return tuple(tool.definition() for tool in self._tools.values())

    def resident(self) -> tuple[Tool, ...]:
        return tuple(tool for tool in self._tools.values() if tool.name in RESIDENT_TOOL_NAMES)

    def loadable_names(self) -> tuple[str, ...]:
        return tuple(tool.name for tool in self._tools.values() if tool.name not in RESIDENT_TOOL_NAMES)

    def resolve_names(self, names: Iterable[str]) -> tuple[tuple[str, ...], tuple[str, ...]]:
        requested = tuple(dict.fromkeys(names))
        loaded = tuple(name for name in requested if name in self._tools and name not in RESIDENT_TOOL_NAMES)
        unknown = tuple(name for name in requested if name not in self._tools)
        return loaded, unknown

    def load_tools(self, names: list[str]) -> ToolResult:
        loaded, unknown = self.resolve_names(names)
        if unknown and not loaded:
            return ToolResult(f"没有这些工具：{', '.join(unknown)}。请核对名字后重新加载。", code="TOOL_NOT_FOUND")
        if not loaded:
            return ToolResult("请求的工具已经常驻。")
        message = f"已加载工具：{', '.join(loaded)}。下一轮可以调用。"
        if unknown:
            message += f"未找到：{', '.join(unknown)}。"
        return ToolResult(message, loaded_tools=loaded)

    def visible_tools(self, loaded: Iterable[str]) -> tuple[Tool, ...]:
        names = RESIDENT_TOOL_NAMES.union(loaded)
        return tuple(tool for tool in self._tools.values() if tool.name in names)

    def instructions(self, loaded_names: Iterable[str] = ()) -> str:
        loaded = tuple(name for name in loaded_names if name in self._tools)
        loadable = tuple(name for name in self.loadable_names() if name not in loaded)
        lines = [
            "你正在使用按需加载工具模式。",
            f"常驻工具：{', '.join(sorted(RESIDENT_TOOL_NAMES))}。",
            "需要尚未加载的工具时，先调用 load_tools，并在 names 中填写工具名。",
            "工具加载成功后，下一轮请求才会看到它的完整参数说明。",
        ]
        if loaded:
            lines.append(f"已经加载的工具：{', '.join(loaded)}。这些工具当前可以直接调用。")
        if loadable:
            lines.append(f"可加载的工具名：{', '.join(loadable)}。")
        return "\n".join(lines)


def get_all_tools() -> tuple[Tool, ...]:
    return get_tool_registry().all()


def get_tool_registry() -> ToolRegistry:
    registry = ToolRegistry()
    registry.register(Tool(
        name=LOAD_TOOLS_NAME,
        description="按名字加载工具的完整参数说明，已加载的工具可以直接调用。",
        input_schema=LoadToolsInput,
        input_prepare=prepare_names,
        call=registry.load_tools,
        permission_level="Lv1",
    ))
    for tool in (
        ADD_TOOL, SUBTRACT_TOOL, MULTIPLY_TOOL,
        REPEAT_TEXT_TOOL, REPEAT_TEXT_LV3_TOOL, REPEAT_TEXT_LV4_TOOL,
    ):
        registry.register(tool)
    return registry
