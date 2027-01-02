# 第 3 课：OpenAI Responses API

## 这节课解决什么问题

当前项目已经支持 OpenAI Chat Completions 和 Anthropic Messages。现在加入 OpenAI Responses API，同时保持上层调用不变：

```python
client.complete(messages, max_tokens=256)
```

## 为什么单独做适配器

三种协议的请求和响应结构不同：

```text
Chat Completions → choices[0].message.content
Responses        → output_text 或 output items
Anthropic        → content[type=text]
```

不要把三种解析逻辑混在一个文件里。

## 代码位置

```text
src/harness_ai/llm/providers/openai_chat.py
src/harness_ai/llm/providers/openai_responses.py
src/harness_ai/llm/providers/anthropic.py
src/harness_ai/llm/client.py
```

## 配置

```env
HARNESS_PROVIDER=openai_responses
HARNESS_API_KEY=你的 OpenAI Key
HARNESS_BASE_URL=https://api.openai.com/v1
HARNESS_MODEL=你的模型名
```

Responses API 请求地址会自动拼成：

```text
https://api.openai.com/v1/responses
```

## 请求结构

Responses API 使用 `input`：

```json
{
  "model": "模型名",
  "input": [
    {
      "role": "user",
      "content": "你好"
    }
  ],
  "max_output_tokens": 256
}
```

### 系统提示放在哪里？

每次调用模型时，同一条系统消息只发送一次。打开该步的 `raw/step_01_raw_request.json`，检查下面两个位置。

| 协议 | 系统提示的位置 | 对话列表 |
|---|---|---|
| OpenAI Responses | 顶层 `instructions` | `input` 中没有 system 消息 |
| Anthropic | 顶层 `system` | `messages` 中没有 system 消息 |
| OpenAI Chat | `messages` 中的 `role="system"` | 保留每条消息原来的位置 |

前两种协议用 [split_system_messages](../src/harness_ai/llm/providers/messages.py) 拆分消息。有多条系统提示时按原顺序用空行连接，没有时省略顶层字段。用户消息、模型回复、工具调用和工具结果保留原顺序。Agent Loop 的下一步仍然要发送该步的系统提示。

## 响应结构

优先读取：

```python
payload["output_text"]
```

如果没有 `output_text`，再从下面的结构提取：

```text
output[]
  → type=message
  → content[]
  → type=output_text
  → text
```

## 三种协议的严格预算

三种适配器严格遵守调用方传入的输出预算：

```text
max_tokens / max_output_tokens
  ↓
到达上限
  ↓
有正文 → 返回正文
没有正文 → 返回明确错误或截断状态
```

适配器不会自动扩大预算，也不会因为 thinking 消耗预算而偷偷重试。这样调用方设置的 token 上限才有确定含义。

## CLI 验收

准备 OpenAI 配置后执行：

```powershell
python -m harness_ai.app.cli --env-file .env --max-tokens 256 "用一句话解释 Responses API"
```

预期看到：

```text
模型文本回答
[provider=openai_responses model=...]
```

低预算验收：

```powershell
python -m harness_ai.app.cli --env-file .env --max-tokens 128 "用一句话解释 Agent Loop"
```

如果模型把预算全部用于 thinking，预期看到明确的无正文错误。如果模型在 128 个 token 内生成了正文，则正常返回。无论哪种结果，Provider 适配器都只发送一次请求，且请求中的 `max_output_tokens` 仍然是 128。

## 当前限制

本课只处理 Responses API 的普通文本响应，还没有处理 Responses API 的 function call output item。工具调用会在 Tool 课程中补上。

## 下一步

下一课比较三种协议的 Tool Call 结构，并统一成 Harness 内部的 ToolCall。
