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

system 消息会被放到 `instructions`。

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

## 三种协议的预算兜底

三种适配器统一处理“输出预算耗尽但没有正文”：

```text
第一次没有正文
  且停止原因表示输出预算耗尽
  ↓
扩大到 max(max_tokens * 4, 1024)
  ↓
重试一次
  ↓
仍没有正文才报错
```

对应适配器：

```text
openai_chat.py
openai_responses.py
anthropic.py
```

这样 Chat Completions 的 `length`、Responses 的 `incomplete_details.reason=max_output_tokens`、Anthropic 的 `stop_reason=max_tokens` 会得到一致处理。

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

预期看到模型仍然返回正文。日志中应出现两次 Responses 请求，第二次使用扩大后的输出预算。

## 当前限制

本课只处理 Responses API 的普通文本响应，还没有处理 Responses API 的 function call output item。工具调用会在 Tool 课程中补上。

## 下一步

下一课比较三种协议的 Tool Call 结构，并统一成 Harness 内部的 ToolCall。
