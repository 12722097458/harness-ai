# harness-ai

这是一个问题驱动的 AI harness 学习项目。

课程大纲从 [`lessons/00-课程大纲.md`](lessons/00-课程大纲.md) 开始，第一课是 [`lessons/01-模型客户端.md`](lessons/01-模型客户端.md)。

当前支持三种模型协议入口：`openai_chat`、`openai_responses` 和 `anthropic`。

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
$env:HARNESS_PROVIDER = "openai_chat"
$env:HARNESS_API_KEY = "..."
$env:HARNESS_BASE_URL = "https://api.openai.com/v1"
$env:HARNESS_MODEL = "gpt-4o-mini"
```

也可以通过 `--env-file` 读取现有的 `.env` 文件。程序只读取配置，不打印密钥。

OpenAI 配置：

```text
HARNESS_PROVIDER=openai_chat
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
python -m harness_ai.app.cli --env-file C:\path\to\.env "用一句话介绍 Agent harness"
```

## 启动

在 PowerShell 中执行：

```powershell
python -m pip install -e .
$env:HARNESS_PROVIDER = "openai_chat"
$env:HARNESS_API_KEY = "你的 API Key"
$env:HARNESS_BASE_URL = "https://api.openai.com/v1"
$env:HARNESS_MODEL = "你的模型名"
python -m harness_ai.app.cli --max-tokens 256 "用一句话介绍 Agent harness"
```

切换 Anthropic：

```powershell
$env:HARNESS_PROVIDER = "anthropic"
$env:HARNESS_API_KEY = "你的 API Key"
$env:HARNESS_BASE_URL = "https://api.anthropic.com"
$env:HARNESS_MODEL = "你的模型名"
python -m harness_ai.app.cli --max-tokens 256 "用一句话介绍 Agent harness"
```

也可以从现有环境文件读取配置：

```powershell
python -m harness_ai.app.cli --env-file C:\path\to\.env --max-tokens 256 "用一句话介绍 Agent harness"
```

`.env` 支持引用已经存在的环境变量：

```text
HARNESS_PROVIDER=anthropic
HARNESS_API_KEY=$DEEPSEEK_API_KEY
HARNESS_BASE_URL=https://api.deepseek.com/anthropic
HARNESS_MODEL=deepseek-v4-pro
```

PowerShell 中先设置变量：

```powershell
$env:DEEPSEEK_API_KEY = "你的 Key"
.\start-web.ps1
```

变量未设置时，启动会直接报错，不会把 `$DEEPSEEK_API_KEY` 字面量发送给模型服务。

## 第 1 课验收

```text
同一个 `ModelClient.complete()` 调用
可以通过 provider 配置切换 OpenAI 和 Anthropic
并返回统一的 ModelResponse
```

人工验收时应看到：

1. 终端输出模型的文本回答。
2. 输出末尾包含 provider、model 和 usage。
3. 将 `HARNESS_PROVIDER` 从 `openai_chat` 改成 `anthropic` 后，调用入口不变。
4. 修改错误的 API Key 时，终端显示模型调用失败，而不是暴露密钥或完整响应。

## 最小对话框

启动：

```powershell
.\start-web.ps1
```

然后打开：

```text
http://127.0.0.1:8000
```

当前页面只发送当前输入，页面中的历史只用于展示，不会再次发送给模型。此阶段还没有 Session、Tool、WebSocket、流式输出和持久化。

运行时日志默认输出到终端。可以通过 `HARNESS_LOG_LEVEL` 设置日志级别。

前后端目录分开：

```text
frontend/                 页面、脚本和样式
src/harness_ai/app/web.py HTTP API 和静态文件服务
```
