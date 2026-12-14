import { useEffect, useState } from 'react'
import { api } from '../api'
import { MoonIcon, SparkIcon } from '../components/Icons'
import { addDays, isoDay, prettyDay, seconds, weekStart } from '../lib/dates'

// V3 evening review: tick what you finished; the rest moves to tomorrow; the AI sums up the day.
function EveningReview() {
  const day = isoDay()
  const [data, setData] = useState(null)
  const [doneIds, setDoneIds] = useState(new Set())
  const [note, setNote] = useState('')
  const [result, setResult] = useState(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  useEffect(() => {
    api.getReview(day).then((d) => {
      setData(d)
      setDoneIds(new Set(d.tasks.filter((t) => t.done).map((t) => t.id)))
      setNote(d.review?.note ?? '')
    })
  }, [day])

  function toggle(id) {
    setDoneIds((s) => {
      const next = new Set(s)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
  }

  async function finish() {
    setBusy(true)
    setError('')
    try {
      setResult(await api.finishDay(day, [...doneIds], note))
      setData(await api.getReview(day)) // moved tasks drop off the list
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  if (!data) return <div className="meta">Loading…</div>
  const open = data.tasks.filter((t) => !t.moved_to)
  const minutes = Object.entries(data.minutes)
  const summary = result?.summary ?? data.review?.summary
  return (
    <div className="two-col">
      <section className="card">
        <div className="card-head">
          <span className="h">What did you finish today?</span>
        </div>
        {open.length === 0 && <div className="empty">No tasks today. Plan your day in Today's plan.</div>}
        {open.map((t) => (
          <label key={t.id} className={`task ${doneIds.has(t.id) ? 'done' : ''}`}>
            <input type="checkbox" checked={doneIds.has(t.id)} onChange={() => toggle(t.id)} />
            <span className="grow">{t.title}</span>
            {!doneIds.has(t.id) && <span className="meta">→ tomorrow</span>}
          </label>
        ))}
        <textarea
          className="note-input"
          value={note}
          onChange={(e) => setNote(e.target.value)}
          placeholder="Anything about today? (optional) e.g. felt tired after lunch, chemistry finally clicked"
        />
        {error && <div className="note yellow">{error}</div>}
        <button className="btn primary full" onClick={finish} disabled={busy}>
          <MoonIcon size={18} />
          {busy ? 'Writing your summary…' : 'Finish my day'}
        </button>
      </section>

      <section className="card">
        <div className="card-head">
          <span className="h">{prettyDay(day, { weekday: 'long', day: 'numeric', month: 'long' })}</span>
        </div>
        <div className="kv">
          <span>Pages written</span>
          <b>{data.pages.length ? data.pages.map((p) => p.title).join(', ') : 'none yet'}</b>
          <span>Time writing</span>
          <b>{minutes.length ? minutes.map(([nb, m]) => `${nb} ${m} min`).join(' · ') : '0 min'}</b>
        </div>
        {result && (
          <div className="note blue">
            {result.done.length} done{result.moved.length ? ` · moved to tomorrow: ${result.moved.join(', ')}` : ''}
            <div className="meta">summary in {seconds(result.ms)}</div>
          </div>
        )}
        {summary ? <div className="prose summary">{summary}</div> : <div className="empty">Your summary shows here.</div>}
      </section>
    </div>
  )
}

// Simple horizontal bars, one colour (it's one measure: hours). Labels carry the names,
// the number is written at the end, and hovering shows the exact value.
const hm = (minutes) => (minutes >= 60 ? `${Math.floor(minutes / 60)}h ${minutes % 60}m` : `${minutes}m`)

function Bars({ rows }) {
  // values are minutes
  const max = Math.max(...rows.map((r) => r.value), 1)
  return (
    <div className="bars">
      {rows.map((r) => (
        <div key={r.label} className="bar-row" title={`${r.label}: ${hm(r.value)}`}>
          <span className="bar-label">{r.label}</span>
          <span className="bar-track">
            {r.value > 0 && <span className="bar" style={{ width: `${(r.value / max) * 100}%` }} />}
          </span>
          <span className="bar-value">{hm(r.value)}</span>
        </div>
      ))}
    </div>
  )
}

// V3 weekly insight: hours per subject and per day, tasks done vs skipped.
function WeeklyInsight() {
  const [ws, setWs] = useState(weekStart())
  const [w, setW] = useState(null)
  const [insight, setInsight] = useState(null)
  const [busy, setBusy] = useState(false)

  useEffect(() => {
    api.insights(ws).then(setW)
  }, [ws])

  async function askAI() {
    setBusy(true)
    try {
      setInsight(await api.insightText(ws))
    } catch (e) {
      setInsight({ insight: e.message })
    } finally {
      setBusy(false)
    }
  }

  if (!w) return <div className="meta">Loading…</div>
  const rate = w.tasks_planned ? Math.round((100 * w.tasks_done) / w.tasks_planned) : null
  return (
    <>
      <div className="day-nav left">
        <button className="btn" onClick={() => { setWs(addDays(ws, -7)); setInsight(null) }}>‹</button>
        <b>
          {prettyDay(w.week_start, { day: 'numeric', month: 'short' })} – {prettyDay(w.week_end, { day: 'numeric', month: 'short' })}
        </b>
        <button className="btn" onClick={() => { setWs(addDays(ws, 7)); setInsight(null) }}>›</button>
      </div>
      <div className="tiles">
        <div className="tile">
          <span className="tile-num">{hm(Math.round(w.total_hours * 60))}</span>
          <span className="meta">time writing</span>
        </div>
        <div className="tile">
          <span className="tile-num">
            {w.tasks_done}/{w.tasks_planned}
          </span>
          <span className="meta">tasks done{rate != null ? ` (${rate}%)` : ''}</span>
        </div>
        <div className="tile">
          <span className="tile-num">{w.tasks_skipped}</span>
          <span className="meta">tasks skipped or moved</span>
        </div>
      </div>
      <div className="two-col">
        <section className="card">
          <div className="card-head">
            <span className="h">Hours per subject</span>
          </div>
          {w.per_notebook.length ? (
            <Bars rows={w.per_notebook.map((n) => ({ label: n.notebook, value: Math.round(n.hours * 60) }))} />
          ) : (
            <div className="empty">No writing time logged this week yet.</div>
          )}
          <div className="card-head top-gap">
            <span className="h">Hours per day</span>
          </div>
          <Bars rows={w.per_day.map((d) => ({ label: prettyDay(d.day, { weekday: 'short' }), value: Math.round(d.hours * 60) }))} />
        </section>
        <section className="card">
          <div className="card-head">
            <span className="h">Skipped most</span>
          </div>
          {w.most_skipped.length ? (
            w.most_skipped.map((t) => (
              <div key={t.title} className="task">
                <span className="grow">{t.title}</span>
                <span className="pill yellow">moved {t.times}×</span>
              </div>
            ))
          ) : (
            <div className="empty">Nothing keeps getting moved. Nice.</div>
          )}
          <button className="btn full top-gap" onClick={askAI} disabled={busy}>
            <SparkIcon size={18} />
            {busy ? 'Thinking…' : 'What does my week say?'}
          </button>
          {insight && <div className="prose summary">{insight.insight}</div>}
        </section>
      </div>
    </>
  )
}

const FEATURE_NAMES = {
  handwriting: 'Handwriting to text',
  plan_day: 'Day planner',
  ask: 'Ask (answer)',
  ask_retrieve: 'Ask (search)',
  embed: 'Indexing',
  flashcards: 'Flashcards',
  explain: 'Explain this',
  day_summary: 'Evening summary',
  weekly_insight: 'Weekly insight',
  hello: 'Test call',
}

// Day 6: the real numbers for your resume.
function YourNumbers() {
  const [s, setS] = useState(null)
  useEffect(() => {
    api.stats().then(setS)
  }, [])
  if (!s) return <div className="meta">Loading…</div>
  const acc = s.handwriting.accuracy
  const hw = s.timing.find((t) => t.feature === 'handwriting')
  return (
    <>
      <div className="tiles">
        <div className="tile">
          <span className="tile-num">{acc != null ? `${Math.round(acc * 100)}%` : '–'}</span>
          <span className="meta">handwriting accuracy ({s.handwriting.pages_checked} checked pages)</span>
        </div>
        <div className="tile">
          <span className="tile-num">{hw ? seconds(hw.median_ms) : '–'}</span>
          <span className="meta">median handwriting read time</span>
        </div>
        <div className="tile">
          <span className="tile-num">{s.days_used}</span>
          <span className="meta">days used{s.first_day ? ` since ${prettyDay(s.first_day)}` : ''}</span>
        </div>
      </div>
      <section className="card">
        <div className="card-head">
          <span className="h">AI response times</span>
        </div>
        {s.timing.length === 0 ? (
          <div className="empty">No AI calls yet.</div>
        ) : (
          <table className="table">
            <thead>
              <tr>
                <th>Feature</th>
                <th>Calls</th>
                <th>Median</th>
                <th>95th percentile</th>
                <th>Worked</th>
              </tr>
            </thead>
            <tbody>
              {s.timing.map((t) => (
                <tr key={t.feature}>
                  <td>{FEATURE_NAMES[t.feature] ?? t.feature}</td>
                  <td>{t.calls}</td>
                  <td>{seconds(t.median_ms)}</td>
                  <td>{seconds(t.p95_ms)}</td>
                  <td>{Math.round(t.success_rate * 100)}%</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
        <p className="meta top-gap">
          Accuracy compares what the AI read with your corrected text, on pages where you pressed <b>Looks right</b> or{' '}
          <b>Save text</b>. Totals: {s.totals.pages} pages, {s.totals.pages_converted} converted, {s.totals.flashcards} flashcards,{' '}
          {s.totals.tasks_done} tasks done.
        </p>
      </section>
    </>
  )
}

export default function ReviewView() {
  // After 5 pm, open on the evening review.
  const [tab, setTab] = useState(() => (new Date().getHours() >= 17 ? 'evening' : 'week'))
  return (
    <div className="view">
      <div className="view-head">
        <h1>Review & insights</h1>
      </div>
      <div className="tabs">
        <button className={tab === 'evening' ? 'on' : ''} onClick={() => setTab('evening')}>
          Evening review
        </button>
        <button className={tab === 'week' ? 'on' : ''} onClick={() => setTab('week')}>
          This week
        </button>
        <button className={tab === 'numbers' ? 'on' : ''} onClick={() => setTab('numbers')}>
          Your numbers
        </button>
      </div>
      {tab === 'evening' && <EveningReview />}
      {tab === 'week' && <WeeklyInsight />}
      {tab === 'numbers' && <YourNumbers />}
    </div>
  )
}
