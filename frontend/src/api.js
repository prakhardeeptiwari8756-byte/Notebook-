// Small helper for calling the FastAPI backend.
const BASE = import.meta.env.VITE_API_URL || ''

async function request(path, options = {}) {
  const res = await fetch(`${BASE}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...options,
  })
  if (res.status === 204) return null // "No content", e.g. after a delete
  const data = await res.json().catch(() => ({}))
  if (!res.ok) throw new Error(data.detail || `Request failed (${res.status})`)
  return data
}

const json = (method, body) => ({ method, body: JSON.stringify(body ?? {}) })

export const api = {
  // Day 1
  health: () => request('/api/health'),
  aiStatus: () => request('/api/ai/status'),
  aiHello: (prompt) => request('/api/ai/hello', json('POST', prompt ? { prompt } : {})),

  // Day 2: notebooks and pages, saved in SQLite by the backend
  listNotebooks: () => request('/api/notebooks'),
  createNotebook: (name) => request('/api/notebooks', json('POST', { name })),
  listPages: (notebookId) => request(`/api/notebooks/${notebookId}/pages`),
  createPage: (notebookId) => request(`/api/notebooks/${notebookId}/pages`, json('POST')),
  getPage: (pageId) => request(`/api/pages/${pageId}`),
  // keepalive lets the save finish even while the tab is closing
  savePage: (pageId, changes, keepalive = false) =>
    request(`/api/pages/${pageId}`, { ...json('PUT', changes), keepalive }),
  deletePage: (pageId) => request(`/api/pages/${pageId}`, { method: 'DELETE' }),
}
