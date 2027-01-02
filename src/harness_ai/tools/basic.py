from pydantic import Field

from ..core.tool import StrictToolInput, Tool


class TwoIntegers(StrictToolInput):
    a: int = Field(description="第一个整数")
    b: int = Field(description="第二个整数")


def add(a: int, b: int) -> int:
    return a + b


def subtract(a: int, b: int) -> int:
    return a - b


def multiply(a: int, b: int) -> int:
    return a * b


ADD_TOOL = Tool("add", "计算两个整数的和", TwoIntegers, add)
SUBTRACT_TOOL = Tool("subtract", "计算 a 减去 b 的差", TwoIntegers, subtract)
MULTIPLY_TOOL = Tool("multiply", "计算两个整数的乘积", TwoIntegers, multiply)
