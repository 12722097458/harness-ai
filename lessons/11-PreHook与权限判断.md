# 第 11 课 · Pre Hook 与权限判断

## 参数合法就能执行吗？

第 10 课会拒绝把字符串 `"10"` 当整数用。但整数 `10` 和 `40` 都是合法的重复次数。我们想在执行前根据预计输出长度决定是否允许这次调用。

本课新增 `repeat_text(text, times)`，只在内存里重复文本。用 `len(text) * times` 计算预计字符数，判断之前不会构造重复后的字符串。20 和 100 是教学阈值，与模型的 Token 预算无关。

## 先在页面验证

运行 `.\start-web.ps1` 或双击 `start-web.bat`。打开 [本地页面](http://127.0.0.1:8000/)，点击「新建对话」。在同一会话里发送三次下面的消息，依次把 `times` 改为 2、10、40。每次回答后展开「模型追踪」，查看 `repeat_text` 这一步。[第 11.5 课](11.5-工具权限等级.md) 会多显示 Lv2 和 `check_permission_level=allow`，下面的长度规则保持不变。

```text
请实际调用 repeat_text 一次，参数为 {"text":"abc","times":2}。成功只返回工具结果，未执行只说明原因，不重试。
```

| times | 预计字符数 | 超过 20 需确认 | 超过 100 拒绝 | 最终决定 | Python 函数 |
|---:|---:|---|---|---|---|
| 2 | 6 | allow | allow | allow | 执行，返回 abcabc |
| 10 | 30 | ask | allow | ask | 未执行，TOOL_APPROVAL_REQUIRED |
| 40 | 120 | ask | deny | deny | 未执行，TOOL_PERMISSION_DENIED |

如果追踪里没有 `repeat_text` 这一步，说明模型没请求它，不能据此判定权限规则生效。首次请求一般还会有一步 `load_tools`，加载成功只表示模型拿到了参数说明。后两次即使工具仍可见，每次调用也要重新判断。

## 代码执行顺序

```text
模型返回 ToolCall
  → Dispatcher 检查工具是否存在、是否可见
  → Pydantic 校验 → 可选 input_prepare → 复验
  → run_pre 接收准备好的参数
      allow → 执行 Python 函数
      ask   → 需确认，本课到此停止该次调用
      deny  → 触发硬红线，拒绝该次调用
  → AgentLoop 用同一调用 ID 把结果或错误传回模型
```

1. [tools/basic.py](../src/harness_ai/tools/basic.py) 定义参数、预计输出长度和普通 Python 函数。
2. [permission/rules.py](../src/harness_ai/permission/rules.py) 定义两条规则，在 `PRE_HOOKS` 中登记。两条规则只针对 `RepeatTextInput`，不改变原有算术工具的行为。
3. [core/hook.py](../src/harness_ai/core/hook.py) 的 `run_pre` 负责合并，优先级为 `deny > ask > allow`。遇到 ask 仍要继续检查，因为后面可能出现 deny。遇到 deny 就能直接结束。Hook 抛出异常或返回无效决定时按 ask 处理。
4. [core/tool_exec.py](../src/harness_ai/core/tool_exec.py) 只允许 allow 走到 `tool.execute_sync()`。模型只提交参数，权限结论由后端生成。

对照 Evo 的 `harness/core/hook.py`、`harness/permission/rules.py` 和 `harness/core/tool_exec.py`，这里保留执行前检查、拒绝优先和异常时不自动放行。学习版用同步函数，暂不做参数改写、审批弹窗和会话授权。

## 从文件核对拒绝证据

打开本次运行的 `summary.json`，找到 `steps[].dispatches[]` 里名字为 `repeat_text` 的记录。第三次提问应包含这些字段。

```json
{
  "arguments": {"text": "abc", "times": 40},
  "pre": {
    "decision": "deny",
    "reason": "预计输出 120 个字符，超过硬上限 100。",
    "checks": ["confirm_long_output=ask", "deny_oversized_output=deny"]
  },
  "executed_arguments": null,
  "code": "TOOL_PERMISSION_DENIED"
}
```

`pre` 为 null 表示在到达权限检查前就失败了，例如参数类型错误。`executed_arguments` 为 null 表示没有进入工具函数。再看下一步的请求文件，用 `call_id` 对照返回给模型的错误。

第 11 课的 `ask` 只报告需要确认，不创建待审批任务。在聊天框回复「同意」不会自动执行。

## 下一步，为什么还要给工具分级？

上面的 `repeat_text` 需要看参数才能判断风险。假如又加入十个写文件工具，它们都需要事先确认，怎样避免重复写十条规则？

对照 Evo，先分清三个问题。

| 问题 | 谁负责 | 以写文件为例 |
|---|---|---|
| 这个工具默认要审批吗？ | 工具权限等级 | `write_file` 声明 Lv3，默认需要确认 |
| 这次调用能执行吗？ | Pre Hook | 如果目标路径触发禁止规则，`deny` 优先于默认的 `ask` |
| 仍需确认时由谁审批？ | 会话授权和运行模式 | 没有适用授权时，普通模式问用户，自动和目标模式可以让 AI 审查员先审查符合条件的调用 |

这里的 `ask` 有两个用法。Pre Hook 返回 `ask` 表示这次调用需要确认。会话设为 `ask` 表示使用普通模式，允许直接执行的工具仍可运行。

[课程大纲](00-课程大纲.md) 的第 11.5 课先加工具等级。第 12 课做审批卡，第 12.5 课让 Agent Loop 等待并恢复，第 13 课处理会话授权。第 14 课学习 Post Hook，第 15～17 课再接入运行模式、AI 审查员和目标执行。
