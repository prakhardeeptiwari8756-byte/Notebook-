import { useEffect, useState } from 'react'
import { api } from '../api'
import { isoDay, prettyDay, seconds } from '../lib/dates'
import { CardsIcon, SparkIcon, TextIcon } from './Icons'

// Day 3: handwriting to text. The page is drawn into a PNG in the browser,
// uploaded, read by the AI, and the typed text comes back here. You can fix it:
// pressing "Save text" also marks the page as checked, which feeds the accuracy number.
function TypedTextCard({ pageId, text, onText, editorRef, onConverted, onError, onView }) {
  const [busy, setBusy] = useState('')
  const [ms, setMs] = useState(null)
  const [draft, setDraft] = useState(text ?? '')
  const [info, setInfo] = useState('')

  // (This card gets key={pageId}, so opening another page starts it fresh with that page's text.)

  async function convert() {
    const editor = editorRef.current
    const ids = editor ? [...editor.getCurrentPageShapeIds()] : []
    if (!ids.length) return onError('This page is empty. Write something first.')
    setBusy('convert')
    setInfo('')
    try {
      // toImage draws the shapes into a picture. scale 2 = sharper, easier to read.
      const { blob } = await editor.toImage(ids, { format: 'png', background: true, scale: 2, padding: 32 })
      const res = await api.convertPage(pageId, blob)
      onText(res.text)
      setDraft(res.text)
      setMs(res.ms)
      onConverted()
    } catch (e) {
      onError(e.message)
    } finally {
      setBusy('')
    }
  }

  async function saveText() {
    setBusy('save')
    try {
      await api.savePage(pageId, { text: draft })
      onText(draft)
      setInfo('Saved. Thanks for checking: this counts toward your accuracy number.')
    } catch (e) {
      onError(e.message)
    } finally {
      setBusy('')
    }
  }

  async function makeCards() {
    setBusy('cards')
    setInfo('')
    try {
      const res = await api.makeFlashcards(pageId, isoDay())
      setInfo(`Made ${res.cards.length} flashcards in ${seconds(res.ms)}.`)
    } catch (e) {
      onError(e.message)
    } finally {
      setBusy('')
    }
  }

  const changed = draft !== (text ?? '')
  return (
    <section className="card">
      <div className="card-head">
        <span className="h">Typed text</span>
        {ms !== null && <span className="meta push">read in {seconds(ms)}</span>}
      </div>
      {text || draft ? (
        <textarea
          className="typed"
          value={draft}
          onChange={(e) => setDraft(e.target.value)}
          spellCheck
          title="Fix any mistakes, then press Save text"
        />
      ) : (
        <div className="empty">
          Write on the page, then press <b>Convert to text</b>. Your handwriting will show up here as typed text.
        </div>
      )}
      {info && <div className="note blue">{info}</div>}
      <div className="row-btns">
        <button className="btn primary" onClick={convert} disabled={!!busy}>
          <TextIcon size={18} />
          {busy === 'convert' ? 'Reading…' : text ? 'Convert again' : 'Convert to text'}
        </button>
        {(text || draft) && (
          <button className="btn" onClick={saveText} disabled={!!busy} title="Save your fixes">
            {busy === 'save' ? 'Saving…' : changed ? 'Save text' : 'Looks right'}
          </button>
        )}
      </div>
      {text && (
        <div className="row-btns">
          <button className="btn" onClick={makeCards} disabled={!!busy}>
            <CardsIcon size={18} />
            {busy === 'cards' ? 'Making cards…' : 'Make flashcards'}
          </button>
          <button className="btn" onClick={() => onView('cards')}>
            Study
          </button>
        </div>
      )}
    </section>
  )
}

// V3: the answer to "Explain this" (the button appears on the toolbar when you select something).
function ExplainCard({ explanation, onClose }) {
  if (!explanation) return null
  return (
    <section className="card explain-card">
      <div className="card-head">
        <span className="h">Explain this</span>
        {explanation.ms != null && <span className="meta">{seconds(explanation.ms)}</span>}
        <button className="mini push" onClick={onClose} title="Close">
          ✕
        </button>
      </div>
      {explanation.loading && <div className="meta">Looking at the part you circled…</div>}
      {explanation.error && <div className="note yellow">{explanation.error}</div>}
      {explanation.explanation && <div className="prose">{explanation.explanation}</div>}
    </section>
  )
}

// Day 5: today's tasks from the planner, with tick boxes.
function TodayCard({ onView }) {
  const day = isoDay()
  const [data, setData] = useState(null)

  useEffect(() => {
    api.getPlan(day).then(setData).catch(() => {})
  }, [day])

  async function toggle(task) {
    const t = await api.setTaskDone(task.id, !task.done)
    setData((d) => ({ ...d, tasks: d.tasks.map((x) => (x.id === t.id ? t : x)) }))
  }

  const blocks = data?.plan?.blocks?.filter((b) => b.kind === 'task') ?? []
  const tasks = data?.tasks ?? []
  const byId = Object.fromEntries(tasks.map((t) => [t.id, t]))
  return (
    <section className="card grow-card">
      <div className="card-head">
        <span className="h">Today · {prettyDay(day)}</span>
        <button className="link push" onClick={() => onView('plan')}>
          Open planner
        </button>
      </div>
      {tasks.length === 0 ? (
        <div className="empty">
          No plan yet. Open the planner, dump your tasks and deadlines, and press <b>Plan my day</b>.
        </div>
      ) : (
        <div className="mini-plan">
          {(blocks.length ? blocks : tasks.map((t) => ({ task_id: t.id, title: t.title }))).map((b, i) => {
            const t = byId[b.task_id]
            return (
              <label key={i} className={`mini-task ${t?.done ? 'done' : ''}`}>
                {t && <input type="checkbox" checked={t.done} onChange={() => toggle(t)} />}
                {b.start && <span className="time">{b.start}</span>}
                <span>{b.title}</span>
              </label>
            )
          })}
        </div>
      )}
    </section>
  )
}

function AiEngineLine() {
  const [status, setStatus] = useState(null)
  useEffect(() => {
    api.aiStatus().then(setStatus).catch(() => setStatus({ offline: true }))
  }, [])
  if (!status) return null
  const ok = status.configured
  return (
    <div className="engine">
      <SparkIcon size={14} />
      {status.offline ? (
        <span className="status bad">Backend offline</span>
      ) : (
        <>
          <span>
            {status.provider} · {status.model || 'no model'}
          </span>
          <span className={`status ${ok ? 'good' : 'warn'}`}>{ok ? 'ready' : 'no API key'}</span>
        </>
      )}
    </div>
  )
}

export default function RightPanel(props) {
  return (
    <div className="right">
      <ExplainCard explanation={props.explanation} onClose={props.onCloseExplanation} />
      {props.pageId != null && props.text !== null && <TypedTextCard key={props.pageId} {...props} />}
      <TodayCard onView={props.onView} />
      <AiEngineLine />
    </div>
  )
}
