from collections.abc import Iterable

from ..core.tool import Tool
from ..llm.types import ToolDefinition
from .basic import ADD_TOOL, LOAD_TOOLS, MULTIPLY_TOOL, SUBTRACT_TOOL


RESIDENT_TOOL_NAMES = frozenset({LOAD_TOOLS.name})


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
        requested = tuple(dict.fromkeys(name.strip() for name in names if name.strip()))
        loaded = tuple(name for name in requested if name in self._tools and name not in RESIDENT_TOOL_NAMES)
        unknown = tuple(name for name in requested if name not in self._tools)
        return loaded, unknown

    def instructions(self, loaded_names: Iterable[str] = ()) -> str:
        loaded = tuple(name for name in loaded_names if name in self._tools)
        loadable = tuple(name for name in self.loadable_names() if name not in loaded)
        lines = [
            "你正在使用按需加载工具模式。",
            f"常驻工具：{', '.join(sorted(RESIDENT_TOOL_NAMES))}。",
            "需要业务工具时，先调用 load_tools，并在 names 中填写工具名。",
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
    return ToolRegistry([LOAD_TOOLS, ADD_TOOL, SUBTRACT_TOOL, MULTIPLY_TOOL])
