const messages = [];
const messagesEl = document.querySelector('#messages');
const inputEl = document.querySelector('#input');
const statusEl = document.querySelector('#status');
const form = document.querySelector('#chat-form');

function render() {
  messagesEl.innerHTML = messages.map((message) =>
    `<div class="message ${message.role}"><strong>${message.role === 'user' ? '你' : '模型'}：</strong>${escapeHtml(message.content)}</div>`
  ).join('');
}

function escapeHtml(value) {
  return value.replace(/[&<>'"]/g, (char) => ({
    '&': '&amp;', '<': '&lt;', '>': '&gt;', "'": '&#39;', '"': '&quot;'
  }[char]));
}

form.addEventListener('submit', async (event) => {
  event.preventDefault();
  const text = inputEl.value.trim();
  if (!text) return;
  messages.push({ role: 'user', content: text });
  inputEl.value = '';
  render();
  statusEl.textContent = '调用模型中……';
  try {
    const response = await fetch('/chat', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ messages }),
    });
    const data = await response.json();
    if (!response.ok) throw new Error(data.detail || '模型调用失败');
    messages.push({ role: 'assistant', content: data.text });
    statusEl.textContent = `${data.provider} · ${data.model} · ${data.usage.total_tokens ?? '-'} tokens`;
    render();
  } catch (error) {
    statusEl.textContent = `调用失败：${error.message}`;
  }
});
