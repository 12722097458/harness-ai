# harness-ai

这是一个问题驱动的 AI harness 学习项目。

第 1 课只解决一个问题。如何用同一个 Python 接口调用 OpenAI 和 Anthropic。

当前范围：

- OpenAI Chat Completions 兼容接口
- Anthropic Messages API
- 统一的 `ModelClient` 接口
- 普通文本回复
- 基础错误处理

暂不包含 Agent Loop、Tool、权限、上下文压缩和多 Agent。

## 配置

可以直接设置环境变量：

```powershell
$env:HARNESS_PROVIDER = "openai"
$env:HARNESS_API_KEY = "..."
$env:HARNESS_BASE_URL = "https://api.openai.com/v1"
$env:HARNESS_MODEL = "gpt-4o-mini"
```

也可以通过 `--env-file` 读取现有的 `.env` 文件。程序只读取配置，不打印密钥。

OpenAI 配置：

```text
HARNESS_PROVIDER=openai
HARNESS_API_KEY=...
HARNESS_BASE_URL=https://api.openai.com/v1
HARNESS_MODEL=...
```

Anthropic 配置：

```text
HARNESS_PROVIDER=anthropic
HARNESS_API_KEY=...
HARNESS_BASE_URL=https://api.anthropic.com
HARNESS_MODEL=...
```

运行：

```powershell
python -m pip install -e .
python -m harness_ai.cli --env-file C:\path\to\.env "用一句话介绍 Agent harness"
```

## 第 1 课验收

```text
同一个 `ModelClient.complete()` 调用
可以通过 provider 配置切换 OpenAI 和 Anthropic
并返回统一的 ModelResponse
```
