import { useEffect, useState } from 'react'
import { api } from '../api'
import { SparkIcon } from './Icons'

function AiEngineCard() {
  const [status, setStatus] = useState(null)
  const [error, setError] = useState('')
  const [reply, setReply] = useState('')
  const [busy, setBusy] = useState(false)
  const [ms, setMs] = useState(null)

  useEffect(() => {
    api.aiStatus().then(setStatus).catch(() => setError('Backend is not running. Start it on port 8000.'))
  }, [])

  async function test() {
    setBusy(true)
    setError('')
    setReply('')
    const t0 = performance.now()
    try {
      const data = await api.aiHello()
      setReply(data.reply)
      setMs(Math.round(performance.now() - t0))
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  const ok = status?.configured
  return (
    <section className="card">
      <div className="card-head">
        <span className="h">AI engine</span>
        <span className="pill green">Day 1</span>
        <span className={`status ${status ? (ok ? 'good' : 'warn') : 'bad'}`}>
          {status ? (ok ? 'Key found' : 'No API key') : 'Offline'}
        </span>
      </div>
      {status && (
        <div className="meta">
          Engine: <b>{status.provider}</b> · model {status.model || 'none'}
          <br />
          Coming later: {status.planned.join(', ')}
        </div>
      )}
      {reply && (
        <div className="note blue">
          {reply}
          {ms !== null && <div className="meta">answered in {(ms / 1000).toFixed(1)} s</div>}
        </div>
      )}
      {error && <div className="note yellow">{error}</div>}
      <button className="btn primary full" onClick={test} disabled={busy || !status}>
        <SparkIcon size={18} />
        {busy ? 'Asking the AI…' : 'Test the AI'}
      </button>
    </section>
  )
}

export default function RightPanel() {
  const today = new Date().toLocaleDateString('en-GB', { weekday: 'short', day: 'numeric', month: 'short' })
  return (
    <div className="right">
      <section className="card">
        <div className="card-head">
          <span className="h">Typed text</span>
          <span className="pill green">Day 3</span>
        </div>
        <div className="empty">
          Write on the page, then press <b>Convert to text</b>. Your handwriting will show up here as typed text.
        </div>
      </section>

      <AiEngineCard />

      <section className="card grow-card">
        <div className="card-head">
          <span className="h">Today · {today}</span>
          <span className="pill green">Day 5</span>
        </div>
        <div className="empty">
          Dump your tasks and deadlines, then press <b>Plan my day</b>. The AI will turn them into a timed schedule.
        </div>
        <div className="grow" />
        <div className="row-btns">
          <button className="btn primary" disabled>Plan my day</button>
          <button className="btn" disabled>Open full planner</button>
        </div>
      </section>
    </div>
  )
}
