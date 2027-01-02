# 第 10 课 · 工具分发、参数校验和 input_prepare

## 如果模型把 9 写成了 "9" 会怎样？

Python 执行 `"9" * 4` 会得到字符串 `"9999"`。函数上的 `a: int` 只提供类型提示，模型也可能生成不符合 JSON Schema 的参数。我们在调用 Python 函数前加一道运行时校验。

## 先看一次失败是怎么恢复的

```text
模型请求 multiply({"a":"9","b":4})
    ↓
Dispatcher 从 Registry 查找工具，检查它在本次请求中是否可见
    ↓
Pydantic 拒绝字符串，Python 乘法函数未执行
    ↓
AgentLoop 按原调用 ID 把 INVALID_TOOL_INPUT 发回模型
    ↓
模型再次请求 multiply({"a":9,"b":4})
    ↓
校验通过 → 有 input_prepare 才做预处理和复验 → 执行 Python 函数
    ↓
工具结果 36 → 模型回答 36
```

模型发起了两次乘法请求，Python 只计算了一次。模型可以决定是否重试，重试仍占用原来的 4 步上限。

## 对照代码

1. [tools/basic.py](../src/harness_ai/tools/basic.py) 让加减乘三个普通函数共用 `TwoIntegers`。两个整数都必填。
2. [core/tool.py](../src/harness_ai/core/tool.py) 用同一个模型生成 JSON Schema 和校验参数。`strict=True` 拒绝数字字符串和布尔值冒充整数，`extra="forbid"` 拒绝未声明字段。
3. [core/tool_exec.py](../src/harness_ai/core/tool_exec.py) 中的 `ToolDispatcher.dispatch()` 负责查找、校验、预处理、执行及错误转换。核心成功路径如下。

```python
validated = tool.input_schema.model_validate(call.arguments)
prepared = validated
if tool.input_prepare:
    prepared = tool.input_prepare(validated)
    prepared = tool.input_schema.model_validate(prepared)
value = tool.execute_sync(prepared.model_dump())
```

4. [tools/registry.py](../src/harness_ai/tools/registry.py) 把 `load_tools` 也注册成普通工具。它的 `input_prepare` 指向 `prepare_names`，先去掉名字首尾的空格，再按出现顺序去重。空数组、空白工具名在校验阶段就会被拒绝。
5. [core/agent_loop.py](../src/harness_ai/core/agent_loop.py) 每步固定一份可见工具。新加载的工具到下一次模型请求才进入工具表。模型原始参数写回历史，执行结果或错误通过同一个调用 ID 回喂。

对照 Evo 的 `harness/core/query_engine.py`、`core/tool.py` 和 `core/tool_exec.py`，本课保留先校验再准备参数的顺序。Evo 的某些预览失败时可回退到校验后的原参数。学习版采用更容易观察的规则，预处理失败就结束该次调用，回传错误。权限与 Hook 留到后续课程。

## 页面验收

在项目根目录执行 `.\start-web.ps1` 或双击 `start-web.bat`。打开 [本地页面](http://127.0.0.1:8000/)，确认标题为第 10 课，点击「新建对话」。

**第一次发送，观察预处理。**

```text
请实际调用 load_tools，严格按原样传入 {"names":["  multiply  ","multiply"]}，保留空格和重复项，用于验证后台预处理。加载成功后调用 multiply 计算 8 乘 7，只返回结果。
```

展开「模型追踪」。第 1 步的模型参数有两个名字，执行参数是 `{"names":["multiply"]}`。第 2 步才看到乘法工具，结果为 56。

**同一会话再次发送，观察参数校验。**

```text
验证严格类型校验：请先实际调用 multiply，严格传 {"a":"9","b":4}，第一次 a 必须为字符串，不要提前修正。若收到工具错误，再用正确的整数参数重试，只返回最后结果。
```

展开追踪，先看到「未执行」和 `INVALID_TOOL_INPUT`，再看到执行参数 `{"a":9,"b":4}` 和结果 36。如果模型直接发了整数，说明只验证了成功路径。真实模型的选择可能随请求变化。

## 在文件中找证据

打开页面追踪末尾的目录，以第二次提问使用的 OpenAI Responses 协议为例。

| 文件 | 观察内容 |
|---|---|
| `raw/step_01_raw_response.json` | 在 `function_call` 中看模型写出的字符串参数 |
| `step_02_request.json` | 查看同一个 `call_id` 的 `function_call_output` 是否包含错误码 |
| `raw/step_02_raw_response.json` | 查看模型新生成的整数参数 |
| `summary.json` | 对照 `steps[].dispatches[]` 中的 `arguments`、`executed_arguments`、`code` 和 `result` |

`executed_arguments` 为 null 表示没有调用函数。函数已执行但抛出异常时，这个字段仍然保留实际入参。

| 错误码 | 含义 |
|---|---|
| `TOOL_NOT_FOUND` | 找不到工具，或加载请求里没有找到可加载的目标 |
| `TOOL_NOT_LOADED` | 工具已注册，但本步尚未下发 |
| `INVALID_TOOL_INPUT` | 参数缺失、类型错误、多余字段或违反输入约束 |
| `TOOL_PREPARE_FAILED` | 预处理或复验失败 |
| `TOOL_EXECUTION_FAILED` | 执行函数时发生异常 |

本课只处理适配器已经解析成字典的参数。供应商返回损坏的 JSON 时仍由协议适配器报错。下一课讨论参数合法后，是否允许执行。
