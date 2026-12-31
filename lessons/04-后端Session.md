# 第 4 课：后端 Session

## 这节课解决什么问题

第 3 课的页面只能显示历史，模型每次只收到当前问题。

本节把消息历史移到后端：

```text
浏览器只发送当前问题
  ↓
后端根据 Cookie 找到 Session
  ↓
追加当前用户消息
  ↓
把 Session.messages 发给模型
  ↓
保存模型回复
```

## 当前实现

```text
src/harness_ai/state/session_store.py
```

核心对象：

```python
@dataclass
class Session:
    id: str
    messages: list[Message]
```

```python
class SessionStore:
    def get_or_create(self, session_id):
        ...
```

网页使用 Cookie 保存 Session ID：

```text
harness_session_id
```

后端接口：

```text
GET  /session  读取当前 Session 历史
POST /chat     使用当前 Session 调用模型
```

## 页面验收

启动：

```powershell
.\start-web.ps1
```

打开：

```text
http://127.0.0.1:8000
```

第一轮输入：

```text
我叫小明
```

第二轮输入：

```text
我叫什么？
```

预期模型回答小明。

然后刷新页面，预期两轮消息仍然显示。

## 当前限制

当前 Session 只保存在 Python 进程内：

- 刷新页面可以恢复
- 同一个 Cookie 可以继续对话
- 服务重启后 Session 会丢失
- 没有 SQLite 或文件持久化
- 没有并发锁
- 没有 Session 过期清理

## 下一课

下一课解决：

```text
服务重启后，如何恢复 Session，而不是丢失对话？
```
