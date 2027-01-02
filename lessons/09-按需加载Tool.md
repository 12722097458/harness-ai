# 第 9 课：按需加载 Tool

## 这节课解决什么问题

第 8 课把 Registry 中的所有工具都交给模型：

```python
tools = registry.all()
```

工具变多后，全部工具的参数 Schema 会占用上下文，也会让模型更难选择正确工具。

Evo 的做法是分成两层：

```text
常驻工具
  load_tools

可加载工具
  add
  subtract
  multiply
```

模型第一次只能看到 `load_tools`。模型需要计算工具时，先请求加载，Agent 校验名字后，在下一轮请求中加入对应工具的 Schema。

## 一次调用的流程

```text
用户：请先加载 multiply 工具，再计算 6 乘 7
  ↓
第一次模型请求
tools = [load_tools]
  ↓
模型调用 load_tools
names = ["multiply"]
  ↓
ToolRegistry 检查名字
  ↓
Session.loaded_tools 加入 multiply
  ↓
第二次模型请求
tools = [load_tools, multiply]
  ↓
模型调用 multiply
arguments = {"a": 6, "b": 7}
  ↓
Agent 执行 Python 函数
  ↓
第三次模型请求
  ↓
返回 42
```

## 代码位置

```text
src/harness_ai/tools/registry.py
src/harness_ai/tools/basic.py
src/harness_ai/core/agent_loop.py
src/harness_ai/state/session_store.py
```

### Registry 只保存工具目录

```python
registry = get_tool_registry()
```

Registry 中有全部工具，但 `resident()` 只返回常驻工具，`resolve_names()` 负责检查模型请求的名字是否存在。

### AgentLoop 维护当前可见工具

```python
active_tools = list(registry.resident())
```

收到 `load_tools` 后，AgentLoop 才把请求的工具加入 `active_tools`。下一次调用模型时，新的 Tool Definition 才会发送出去。

### Session 保存已加载工具

```python
session.loaded_tools = ["multiply"]
```

这样同一个 Session 的下一次提问仍然可以直接使用已经加载的工具。加载工具不会授予额外权限，它只改变当前会话看得到的 Schema。

## 页面验收

新建一个对话，在输入框填写：

```text
请先加载 multiply 工具，再计算 6 乘 7，只返回结果
```

预期模型回答：

```text
42
```

预期状态栏包含：

```text
loaded=multiply
loaded_now=multiply
called=load_tools,multiply
steps=3
```

再次发送：

```text
用 multiply 计算 8 乘 9
```

此时 `multiply` 已经在当前 Session 的 `loaded` 列表中，模型可以直接调用，不需要再次加载。

## 当前限制

- 只按精确工具名加载
- 没有工具分组
- 没有按会话模式过滤
- 没有权限审批
- 没有压缩时回收已加载工具
- 第 9 课的 `load_tools` 在 AgentLoop 中有专用分支，[第 10 课](10-ToolDispatcher.md) 将它移入统一分发流程

下一课继续解决参数校验，防止模型传入错误参数后直接执行 Python 函数。
