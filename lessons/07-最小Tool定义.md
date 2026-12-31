# 第 7 课：最小 Tool 定义

## 这节课解决什么问题

模型只能输出文字时，无法执行真实动作。

本节让模型请求调用一个普通 Python 函数：

```text
模型返回 function_call
  ↓
AgentLoop 找到 Tool
  ↓
执行 Python 函数
  ↓
提交 function_call_output
  ↓
模型生成最终回答
```

## 当前 Tool

文件：

```text
src/harness_ai/core/tool.py
src/harness_ai/tools/basic.py
```

当前只有一个：

```python
def add(a: int, b: int) -> int:
    return a + b
```

它被包装成：

```python
ADD_TOOL = Tool(
    name="add",
    description="计算两个整数的和",
    parameters={...},
    call=add,
)
```

## AgentLoop 的变化

模型返回普通文本时直接结束。

模型返回 Tool Call 时：

1. 按名称查找 Tool。
2. 解析模型提供的 JSON 参数。
3. 执行普通 Python 函数。
4. 把函数结果变成 `function_call_output`。
5. 再次调用模型。

## 页面验收

启动：

```powershell
.\start-web.ps1
```

输入：

```text
请调用 add 工具计算 2 加 3，只返回计算结果
```

预期：

```text
模型：5
steps=2
```

这说明第一步是模型请求 Tool，第二步是模型读取 Tool 结果后生成最终答案。

## 当前限制

- 只有 `add` 一个 Tool
- OpenAI Responses、OpenAI Chat 和 Anthropic 都有独立的 Tool 协议适配
- 没有 Tool Registry
- 没有参数校验
- 没有权限判断
- 没有 pre hook、审批和 post hook
- 不支持异步 Tool

当前页面验收使用 OpenAI Responses。三种 Provider Adapter 会把各自的 Tool Call 和 Tool Result 转换成同一套内部结构。

## 下一课

下一课解决：

```text
Tool 越来越多时，如何统一注册和查找？
```
