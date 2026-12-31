from ..core.tool import Tool


def add(a: int, b: int) -> int:
    return a + b


ADD_TOOL = Tool(
    name="add",
    description="计算两个整数的和",
    parameters={
        "type": "object",
        "properties": {
            "a": {"type": "integer", "description": "第一个整数"},
            "b": {"type": "integer", "description": "第二个整数"},
        },
        "required": ["a", "b"],
        "additionalProperties": False,
    },
    call=add,
)


def subtract(a: int, b: int) -> int:
    return a - b


SUBTRACT_TOOL = Tool(
    name="subtract",
    description="计算两个整数的差",
    parameters={
        "type": "object",
        "properties": {
            "a": {"type": "integer", "description": "被减数"},
            "b": {"type": "integer", "description": "减数"},
        },
        "required": ["a", "b"],
        "additionalProperties": False,
    },
    call=subtract,
)


def multiply(a: int, b: int) -> int:
    return a * b


MULTIPLY_TOOL = Tool(
    name="multiply",
    description="计算两个整数的乘积",
    parameters={
        "type": "object",
        "properties": {
            "a": {"type": "integer", "description": "第一个整数"},
            "b": {"type": "integer", "description": "第二个整数"},
        },
        "required": ["a", "b"],
        "additionalProperties": False,
    },
    call=multiply,
)


def load_tools(names: list[str]) -> str:
    return f"已收到加载请求：{', '.join(names) or '没有指定工具'}"


LOAD_TOOLS = Tool(
    name="load_tools",
    description="按工具名加载隐藏工具的完整参数说明。需要使用业务工具时，先调用它。",
    parameters={
        "type": "object",
        "properties": {
            "names": {
                "type": "array",
                "items": {"type": "string"},
                "description": "需要加载的工具名，可以一次填写多个",
            }
        },
        "required": ["names"],
        "additionalProperties": False,
    },
    call=load_tools,
)
