import { useEffect, useRef, useState } from 'react'
import { api } from '../api'
import { ChatIcon } from '../components/Icons'
import { seconds } from '../lib/dates'

// Turns "... [1] ... [2]" in the answer into small clickable numbers.
function AnswerText({ text, citations, onCite }) {
  return text.split(/(\[\d+\])/g).map((part, i) => {
    const m = part.match(/^\[(\d+)\]$/)
    const c = m && citations.find((x) => x.n === Number(m[1]))
    return c ? (
      <button key={i} className="cite" onClick={() => onCite(c)} title={`${c.title} (${c.notebook})`}>
        {c.n}
      </button>
    ) : (
      <span key={i}>{part}</span>
    )
  })
}

// V2: ask a question, get an answer from YOUR notes, with links to the pages it used.
export default function AskView({ onOpen }) {
  const [status, setStatus] = useState(null)
  const [chat, setChat] = useState([]) // [{question, answer, citations, ms}]
  const [question, setQuestion] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const endRef = useRef(null)

  const loadStatus = () => api.askStatus().then(setStatus).catch(() => {})
  useEffect(() => {
    loadStatus()
  }, [])
  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [chat])

  async function ask(e) {
    e.preventDefault()
    const q = question.trim()
    if (!q) return
    setBusy(true)
    setError('')
    try {
      const res = await api.ask(q)
      setChat((c) => [...c, { question: q, ...res }])
      setQuestion('')
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  async function reindex() {
    setBusy(true)
    try {
      await api.reindex()
      await loadStatus()
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  const open = (c) => onOpen(c.notebook_id, c.page_id)
  return (
    <div className="view ask">
      <div className="view-head row">
        <div>
          <h1>Ask your notebook</h1>
          <p className="meta">
            Answers come only from pages you've converted to text, with numbers that link to the page.
          </p>
        </div>
        {status && (
          <div className="meta index-status">
            {status.pages_with_text} pages · {status.chunks} chunks in {status.store}
            <button className="link" onClick={reindex} disabled={busy} title="Rebuild the search index from all pages">
              Rebuild index
            </button>
          </div>
        )}
      </div>

      <div className="chat">
        {chat.length === 0 && (
          <div className="empty">
            Try: <i>"What is Newton's second law?"</i> or <i>"Summarise my notes on photosynthesis"</i>.
          </div>
        )}
        {chat.map((m, i) => (
          <div key={i} className="qa">
            <div className="q">{m.question}</div>
            <div className="a">
              <div className="prose">
                <AnswerText text={m.answer} citations={m.citations} onCite={open} />
              </div>
              {m.citations.length > 0 && (
                <div className="sources">
                  {m.citations
                    .filter((c) => c.used)
                    .map((c) => (
                      <button key={c.n} className="source" onClick={() => open(c)}>
                        <span className="cite">{c.n}</span>
                        <b>{c.title}</b> · {c.notebook}
                        <span className="snippet">{c.snippet}</span>
                      </button>
                    ))}
                </div>
              )}
              <div className="meta">answered in {seconds(m.ms)}</div>
            </div>
          </div>
        ))}
        <div ref={endRef} />
      </div>

      {error && <div className="note yellow">{error}</div>}
      <form className="ask-box" onSubmit={ask}>
        <ChatIcon size={18} />
        <input value={question} onChange={(e) => setQuestion(e.target.value)} placeholder="Ask anything about your notes…" />
        <button className="btn primary" disabled={busy || !question.trim()}>
          {busy ? 'Thinking…' : 'Ask'}
        </button>
      </form>
    </div>
  )
}
