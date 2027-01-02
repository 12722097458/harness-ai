const messagesEl = document.querySelector('#messages');
const sessionsEl = document.querySelector('#sessions');
const newSessionEl = document.querySelector('#new-session');
const inputEl = document.querySelector('#input');
const maxTokensEl = document.querySelector('#max-tokens');
const contextWindowEl = document.querySelector('#context-window');
const statusEl = document.querySelector('#status');
const traceEl = document.querySelector('#trace');
const form = document.querySelector('#chat-form');

function showTrace(trace) {
  traceEl.hidden = !trace;
  if (!trace) return;
  const usage = trace.usage;
  const cache = n => n == null ? '缓存未提供' : `缓存命中 ${n} tokens`;
  traceEl.querySelector('summary').textContent =
    `模型追踪 · ${trace.steps.length} 次请求 · 共 ${usage.total_tokens ?? '未知'} tokens · ${cache(usage.cached_tokens)}`;
  const rows = traceEl.querySelector('#steps');
  rows.replaceChildren();
  for (const step of trace.steps) {
    const row = document.createElement('div');
    const u = step.usage;
    const dispatches = (step.dispatches || []).map(item => [
      `模型参数 ${JSON.stringify(item.arguments)}`,
      item.pre && `Pre Hook · ${item.pre.permission_level || '等级未记录'} · ${item.pre.decision}（${item.pre.checks.join('，')}）`,
      item.executed_arguments == null ? '未执行' : `执行参数 ${JSON.stringify(item.executed_arguments)}`,
      `${item.name} · ${item.code || '成功'} · ${item.result}`,
    ].filter(Boolean).join('\n'));
    row.textContent = [
      `第 ${step.step} 步 · ${step.requested_tools.join(', ') || '文本回复'} · ${step.elapsed_ms} ms`,
      `可见工具 ${step.visible_tools.join(', ') || '无'}`,
      ...dispatches,
      `实际输入 ${u.input_tokens ?? '未知'} · 输出 ${u.output_tokens ?? '未知'} · 其中推理 ${u.reasoning_tokens ?? '未提供'} · ${cache(u.cached_tokens)}`,
      `推理摘要 ${step.reasoning_summary || '未提供'}`,
      step.raw_request_file && `原始请求体 ${step.raw_request_file}`,
      step.request_file && `格式化请求体 ${step.request_file}`,
      step.raw_response_file && `供应商响应体 ${step.raw_response_file}`,
      step.response_file && `Harness 标准化响应 ${step.response_file}`,
    ].filter(Boolean).join('\n');
    rows.append(row);
  }
  traceEl.querySelector('code').textContent = trace.saved ? trace.path : '追踪文件未完整保存，请检查终端日志';
}

function appendMessage(role, content) {
  const messageEl = document.createElement('div');
  messageEl.className = `message ${role}`;
  const label = document.createElement('strong');
  label.textContent = role === 'user' ? '你：' : '模型：';
  messageEl.append(label, ` ${content}`);
  messagesEl.append(messageEl);
}

async function loadSession() {
  const response = await fetch('/session');
  const data = await response.json();
  for (const message of data.messages) {
    appendMessage(message.role, message.content);
  }
}

function clearMessages() {
  messagesEl.innerHTML = '';
  statusEl.textContent = '';
  showTrace(null);
}

async function loadSessions() {
  const response = await fetch('/sessions');
  const data = await response.json();
  sessionsEl.innerHTML = '';
  for (const session of data.sessions) {
    const row = document.createElement('div');
    row.className = `session-row${session.id === data.current_id ? ' active' : ''}`;
    const select = document.createElement('button');
    select.className = 'session-select';
    select.textContent = `${session.title} (${session.message_count})`;
    select.onclick = async () => {
      const selected = await fetch(`/sessions/${session.id}/select`, { method: 'POST' });
      const selectedData = await selected.json();
      clearMessages();
      for (const message of selectedData.messages) appendMessage(message.role, message.content);
      await loadSessions();
    };
    const remove = document.createElement('button');
    remove.className = 'session-delete';
    remove.textContent = '删';
    remove.onclick = async () => {
      const deleted = await fetch(`/sessions/${session.id}`, { method: 'DELETE' });
      const deletedData = await deleted.json();
      if (deleted.ok) {
        clearMessages();
        for (const message of deletedData.messages || []) appendMessage(message.role, message.content);
        await loadSession();
        await loadSessions();
      }
    };
    row.append(select, remove);
    sessionsEl.append(row);
  }
}

newSessionEl.onclick = async () => {
  await fetch('/sessions', { method: 'POST' });
  clearMessages();
  statusEl.textContent = '已新建对话';
  await loadSessions();
};

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  const text = inputEl.value.trim();
  if (!text) return;
  appendMessage('user', text);
  inputEl.value = '';
  showTrace(null);
  statusEl.textContent = '调用模型中……';
  try {
    const response = await fetch('/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        message: text,
        max_tokens: Number(maxTokensEl.value),
        context_window: Number(contextWindowEl.value),
      }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || '模型调用失败');
    appendMessage('assistant', data.text);
    showTrace(data.trace);
    const context = data.context;
    const tools = Array.isArray(data.tools) ? data.tools : [];
    const loaded = Array.isArray(data.loaded_tools) ? data.loaded_tools : [];
    const loadedThisRun = Array.isArray(data.loaded_this_run) ? data.loaded_this_run : [];
    statusEl.textContent = `${data.provider} · ${data.model} · visible=${(data.available_tools || []).join(',') || '-'} · loaded=${loaded.join(',') || '-'} · loaded_now=${loadedThisRun.join(',') || '-'} · called=${tools.join(',') || '-'} · input=${context.input_tokens} · output=${context.output_tokens}/${context.requested_output_tokens} · context=${context.reserved_tokens}/${context.context_window} · steps=${data.steps} · truncated=${data.truncated}`;
    await loadSessions();
  } catch (error) {
    statusEl.textContent = `调用失败：${error.message}`;
  }
});

loadSession().catch((error) => {
  statusEl.textContent = `加载 Session 失败：${error.message}`;
});

loadSessions().catch((error) => {
  statusEl.textContent = `加载会话列表失败：${error.message}`;
});
