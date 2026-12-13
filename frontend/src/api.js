// Small helper for calling the FastAPI backend.
const BASE = import.meta.env.VITE_API_URL || ''

async function request(path, options = {}) {
  const res = await fetch(`${BASE}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  })
  const data = await res.json().catch(() => ({}))
  if (!res.ok) throw new Error(data.detail || `Request failed (${res.status})`)
  return data
}

export const api = {
  health: () => request('/api/health'),
  aiStatus: () => request('/api/ai/status'),
  aiHello: (prompt) =>
    request('/api/ai/hello', { method: 'POST', body: JSON.stringify(prompt ? { prompt } : {}) }),
}
