# 第 5 课：Session 持久化

## 这节课解决什么问题

第 4 课的 Session 只存在于 Python 进程内，服务重启后会丢失。

本节把 Session 保存到本地 JSON 文件：

```text
Session.messages
  ↓
.data/sessions/<session_id>/session.json
  ↓
服务重启
  ↓
根据 Cookie 重新加载
```

## 代码位置

```text
src/harness_ai/state/session_store.py
```

核心操作：

```python
session = store.get_or_create(session_id)
store.save(session)
```

每个 Session 一个文件：

```text
.data/sessions/<session_id>/session.json
```

写入时先写临时文件，再替换目标文件，避免直接覆盖时留下半个 JSON。

## 页面验收

1. 启动项目：

```powershell
.\start-web.ps1
```

2. 打开：

```text
http://127.0.0.1:8000
```

3. 输入：

```text
我叫小明
```

4. 关闭服务窗口。

5. 再次执行：

```powershell
.\start-web.ps1
```

6. 刷新网页。

预期：

```text
之前的“我叫小明”和模型回复仍然显示
```

## 当前限制

当前实现仍然是学习版：

- JSON 文件存储
- 没有数据库
- 没有跨进程锁
- 没有 Session 过期清理
- 损坏文件会当作新 Session 处理
- 没有用户鉴权

## 下一课

下一课解决：

```text
Tool 如何定义、注册，并让模型请求调用？
```
