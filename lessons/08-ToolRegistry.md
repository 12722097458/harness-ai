# 第 8 课：Tool Registry

## 这节课解决什么问题

第 7 课直接写：

```python
tools=[ADD_TOOL]
```

工具变多后，调用方会被具体工具绑定。本节引入 Tool Registry，统一负责：

- 注册 Tool
- 检查重名
- 按名称查找
- 返回全部 Tool
- 生成模型可见的 Tool Definition

## 代码位置

```text
src/harness_ai/tools/registry.py
```

调用方现在使用：

```python
available_tools = get_all_tools()
```

然后交给 AgentLoop：

```python
tools=available_tools
```

## 页面验收

输入：

```text
请调用 add 工具计算 7 加 8，只返回结果
```

预期状态栏：

```text
available=add · called=add · steps=2
```

预期模型回答：

```text
15
```

`available=add` 说明 Registry 把 Tool 提供给了模型。

`called=add` 说明模型实际请求并执行了这个 Tool。

## 当前限制

- Registry 目前只有一个 Tool
- 还没有按 mode 或 origin 过滤
- 还没有 Skill 门控
- 还没有权限判断
- 还没有懒加载

## 下一课

下一课解决：

```text
模型传入错误参数时，如何通过 Dispatcher 和 Schema 阻止错误执行？
```
