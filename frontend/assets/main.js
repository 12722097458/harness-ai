const messagesEl = document.querySelector('#messages');
const inputEl = document.querySelector('#input');
const maxTokensEl = document.querySelector('#max-tokens');
const contextWindowEl = document.querySelector('#context-window');
const statusEl = document.querySelector('#status');
const form = document.querySelector('#chat-form');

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

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  const text = inputEl.value.trim();
  if (!text) return;
  appendMessage('user', text);
  inputEl.value = '';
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
    const context = data.context;
    statusEl.textContent = `${data.provider} · ${data.model} · input=${context.input_tokens} · output=${context.output_tokens}/${context.requested_output_tokens} · context=${context.reserved_tokens}/${context.context_window} · steps=${data.steps} · truncated=${data.truncated}`;
  } catch (error) {
    statusEl.textContent = `调用失败：${error.message}`;
  }
});

loadSession().catch((error) => {
  statusEl.textContent = `加载 Session 失败：${error.message}`;
});
