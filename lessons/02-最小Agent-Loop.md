# 第 2 课：最小 Agent Loop

## 这节课解决什么问题

第 1 课只能调用模型一次。现在解决这个问题：

```text
模型输出被截断时，程序如何继续请求，而不是直接结束？
```

这节课还不加入 Tool。Tool 会在下一课进入循环。

## 当前循环

```text
准备消息
  ↓
调用模型
  ↓
读取 stop_reason
  ├─ 正常结束 → 返回结果
  └─ max_tokens / length → 加入继续提示并再次调用
```

代码位置：

```text
src/harness_ai/core/agent_loop.py
```

## 核心代码

```python
for step in range(1, max_steps + 1):
    response = client.complete(history, max_tokens=max_tokens)
    history.append(Message(role="assistant", content=response.text))

    if response.stop_reason not in {"length", "max_tokens"}:
        return response

    history.append(Message(
        role="user",
        content="请继续完成上一条回答，不要重复已经输出的内容。",
    ))
```

这里有三个重要点：

1. 每一步都重新调用模型。
2. 模型响应会进入下一步的消息历史。
3. 循环必须有 `max_steps`，防止无限调用。

## stop_reason

供应商响应会告诉我们模型为什么停止：

```text
正常结束       → 返回最终答案
length         → 输出长度限制
max_tokens     → token 预算耗尽
```

OpenAI 和 Anthropic 的字段名字不同，Provider Adapter 会把它们统一成：

```python
ModelResponse.stop_reason
```

## 当前边界

当前 Loop 只能处理“继续生成”。它还不能：

- 调用 Tool
- 判断工具参数
- 等待审批
- 把工具结果回喂模型
- 派发 SubAgent

这些能力会在后续课程逐步加入。

## CLI 验收

普通请求：

```powershell
python -m harness_ai.app.cli --env-file .env --max-tokens 256 "用一句话解释 Agent Loop"
```

预期看到：

```text
模型回答
[provider=... model=... steps=1 truncated=False usage=...]
```

较长请求：

```powershell
python -m harness_ai.app.cli --env-file .env --max-tokens 128 "详细解释 Agent Loop 的工作原理"
```

预期看到：

```text
steps 大于 1
```

如果模型仍然没有在最大步骤内结束，还会看到：

```text
truncated=True
```

这表示循环保护生效，没有无限调用模型。

## 日志

运行时会记录最小阶段信息：

```text
agent_start
agent_step
llm_request
llm_response
agent_finish
```

日志只记录模型名、地址、步骤、状态和停止原因，不记录 API Key、完整 Prompt 或完整模型回复。

CLI 运行时会直接在终端看到日志。网页运行时会在启动 FastAPI 的终端看到日志。

## 下一课

下一课解决这个问题：

```text
如何让模型请求调用一个真实 Python Tool？
```
