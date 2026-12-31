const messagesEl = document.querySelector('#messages');
const inputEl = document.querySelector('#input');
const maxTokensEl = document.querySelector('#max-tokens');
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
      }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || '模型调用失败');
    appendMessage('assistant', data.text);
    statusEl.textContent = `${data.provider} · ${data.model} · steps=${data.steps} · truncated=${data.truncated} · ${data.usage.total_tokens ?? '-'} tokens`;
  } catch (error) {
    statusEl.textContent = `调用失败：${error.message}`;
  }
});
