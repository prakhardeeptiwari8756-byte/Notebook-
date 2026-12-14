// Every call the frontend makes to the FastAPI backend lives in this one file.
// Each function = one route. Open http://localhost:8000/docs to try the same routes by hand.
const BASE = import.meta.env.VITE_API_URL || ''

async function request(path, options = {}) {
  const isForm = options.body instanceof FormData
  const res = await fetch(`${BASE}${path}`, {
    // For a FormData upload (an image) the browser sets the Content-Type itself.
    headers: isForm ? {} : { 'Content-Type': 'application/json' },
    ...options,
  })
  if (res.status === 204) return null // "No content", e.g. after a delete
  const data = await res.json().catch(() => ({}))
  if (!res.ok) {
    const detail = Array.isArray(data.detail) ? data.detail.map((d) => d.msg).join(', ') : data.detail
    throw new Error(detail || `Request failed (${res.status})`)
  }
  return data
}

const json = (method, body) => ({ method, body: JSON.stringify(body ?? {}) })
const qs = (params) => new URLSearchParams(Object.entries(params).filter(([, v]) => v != null)).toString()

function form(fields) {
  const f = new FormData()
  for (const [k, v] of Object.entries(fields)) if (v != null) f.append(k, v)
  return { method: 'POST', body: f }
}

export const api = {
  // Day 1: health and AI engine
  health: () => request('/api/health'),
  aiStatus: () => request('/api/ai/status'),
  aiHello: (prompt) => request('/api/ai/hello', json('POST', prompt ? { prompt } : {})),

  // Day 2: notebooks and pages (SQLite)
  listNotebooks: () => request('/api/notebooks'),
  createNotebook: (name) => request('/api/notebooks', json('POST', { name })),
  listPages: (notebookId) => request(`/api/notebooks/${notebookId}/pages`),
  createPage: (notebookId) => request(`/api/notebooks/${notebookId}/pages`, json('POST')),
  getPage: (pageId) => request(`/api/pages/${pageId}`),
  // keepalive lets the save finish even while the tab is closing
  savePage: (pageId, changes, keepalive = false) =>
    request(`/api/pages/${pageId}`, { ...json('PUT', changes), keepalive }),
  deletePage: (pageId) => request(`/api/pages/${pageId}`, { method: 'DELETE' }),

  // Day 3: handwriting to text (upload the page as a PNG)
  convertPage: (pageId, pngBlob) => request(`/api/pages/${pageId}/convert`, form({ image: pngBlob })),

  // Day 4: keyword search and library
  search: (q) => request(`/api/search?${qs({ q })}`),
  library: () => request('/api/library'),

  // Day 5: day planner and tasks
  getPlan: (day) => request(`/api/plan?${qs({ day })}`),
  makePlan: (body) => request('/api/plan', json('POST', body)),
  addTask: (day, title) => request('/api/tasks', json('POST', { day, title })),
  setTaskDone: (id, done) => request(`/api/tasks/${id}`, json('PATCH', { done })),
  deleteTask: (id) => request(`/api/tasks/${id}`, { method: 'DELETE' }),

  // Day 6: your numbers
  stats: () => request('/api/stats'),

  // V2: ask your notebook
  ask: (question) => request('/api/ask', json('POST', { question })),
  askStatus: () => request('/api/ask/status'),
  reindex: () => request('/api/ask/reindex', json('POST')),

  // V2: flashcards
  makeFlashcards: (pageId, day, count = 6) => request(`/api/pages/${pageId}/flashcards`, json('POST', { day, count })),
  listFlashcards: (notebookId) => request(`/api/flashcards?${qs({ notebook_id: notebookId })}`),
  dueFlashcards: (day, notebookId) => request(`/api/flashcards/due?${qs({ day, notebook_id: notebookId })}`),
  reviewFlashcard: (id, grade, day) => request(`/api/flashcards/${id}/review`, json('POST', { grade, day })),
  deleteFlashcard: (id) => request(`/api/flashcards/${id}`, { method: 'DELETE' }),

  // V3: explain this, evening review, weekly insight
  explain: (pngBlob, pageId, question) => request('/api/explain', form({ image: pngBlob, page_id: pageId, question })),
  getReview: (day) => request(`/api/review?${qs({ day })}`),
  finishDay: (day, doneIds, note) => request('/api/review', json('POST', { day, done_ids: doneIds, note })),
  insights: (weekStart) => request(`/api/insights?${qs({ week_start: weekStart })}`),
  insightText: (weekStart) => request('/api/insights/ai', json('POST', { week_start: weekStart })),
}
