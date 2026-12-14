import { useEffect, useState } from 'react'
import { api } from '../api'
import { addDays, isoDay, nowHHMM, prettyDay, seconds } from '../lib/dates'
import { CalendarIcon, TrashIcon } from '../components/Icons'

const toMin = (hhmm) => Number(hhmm.slice(0, 2)) * 60 + Number(hhmm.slice(3, 5))
const PX_PER_MIN = 2.2

// Day 5: dump tasks in a box, the AI returns a timed plan, shown as a schedule.
export default function PlannerView() {
  const [day, setDay] = useState(isoDay())
  const [data, setData] = useState(null)
  const [dump, setDump] = useState('')
  const [start, setStart] = useState('09:00')
  const [end, setEnd] = useState('21:00')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [newTask, setNewTask] = useState('')

  useEffect(() => {
    api.getPlan(day).then((d) => {
      setData(d)
      setDump(d.dump)
      if (d.plan?.start_time) setStart(d.plan.start_time)
      if (d.plan?.end_time) setEnd(d.plan.end_time)
    })
  }, [day])

  async function plan() {
    setBusy(true)
    setError('')
    try {
      const now = day === isoDay() ? nowHHMM() : start
      setData(await api.makePlan({ day, dump, start_time: start, end_time: end, now }))
    } catch (e) {
      setError(e.message)
    } finally {
      setBusy(false)
    }
  }

  async function toggle(task) {
    const t = await api.setTaskDone(task.id, !task.done)
    setData((d) => ({ ...d, tasks: d.tasks.map((x) => (x.id === t.id ? t : x)) }))
  }

  async function add(e) {
    e.preventDefault()
    if (!newTask.trim()) return
    const t = await api.addTask(day, newTask.trim())
    setData((d) => ({ ...d, tasks: [...d.tasks, t] }))
    setNewTask('')
  }

  async function remove(task) {
    await api.deleteTask(task.id)
    setData((d) => ({ ...d, tasks: d.tasks.filter((x) => x.id !== task.id) }))
  }

  const tasks = data?.tasks ?? []
  const byId = Object.fromEntries(tasks.map((t) => [t.id, t]))
  const blocks = data?.plan?.blocks ?? []
  const first = blocks.length ? toMin(blocks[0].start) : 0
  const carried = tasks.filter((t) => t.carried_over > 0 && !t.done)

  return (
    <div className="view">
      <div className="view-head row">
        <div>
          <h1>Day planner</h1>
          <p className="meta">Dump everything on your mind, one per line. Add times ("1h") or deadlines ("due Fri") if you know them.</p>
        </div>
        <div className="day-nav">
          <button className="btn" onClick={() => setDay(addDays(day, -1))}>‹</button>
          <b>{day === isoDay() ? 'Today' : prettyDay(day)}</b>
          <button className="btn" onClick={() => setDay(addDays(day, 1))}>›</button>
        </div>
      </div>

      <div className="two-col">
        <section className="card">
          <div className="card-head">
            <span className="h">Task dump</span>
          </div>
          {carried.length > 0 && (
            <div className="note yellow">
              Moved here from earlier days: {carried.map((t) => t.title).join(', ')}. The planner will fit them in first.
            </div>
          )}
          <textarea
            disabled={data?.day !== day} // wait until this day's plan has loaded
            className="dump"
            value={dump}
            onChange={(e) => setDump(e.target.value)}
            placeholder={'Physics worksheet due tomorrow\nRevise chemistry bonding 1h\nGym\nCall mom\nFinish history essay intro (due Friday)'}
          />
          <div className="row-btns">
            <label className="time-input">
              From <input type="time" value={start} onChange={(e) => setStart(e.target.value)} />
            </label>
            <label className="time-input">
              To <input type="time" value={end} onChange={(e) => setEnd(e.target.value)} />
            </label>
          </div>
          {error && <div className="note yellow">{error}</div>}
          <button className="btn primary full" onClick={plan} disabled={busy || !dump.trim()}>
            <CalendarIcon size={18} />
            {busy ? 'Planning…' : blocks.length ? 'Plan again' : 'Plan my day'}
          </button>
          {data?.plan?.advice && (
            <div className="note blue">
              {data.plan.advice}
              {data.plan.ms != null && <div className="meta">planned in {seconds(data.plan.ms)}</div>}
            </div>
          )}

          <div className="card-head top-gap">
            <span className="h">Tasks</span>
            <span className="meta push">
              {tasks.filter((t) => t.done).length}/{tasks.length} done
            </span>
          </div>
          {tasks.map((t) => (
            <div key={t.id} className={`task ${t.done ? 'done' : ''}`}>
              <input type="checkbox" checked={t.done} onChange={() => toggle(t)} />
              <span className="grow">{t.title}</span>
              {t.priority === 'high' && <span className="pill red">high</span>}
              {t.carried_over > 0 && <span className="pill yellow">moved {t.carried_over}×</span>}
              <span className="meta">{t.estimate_minutes} min</span>
              <button className="mini" onClick={() => remove(t)} title="Delete task">
                <TrashIcon size={14} />
              </button>
            </div>
          ))}
          <form onSubmit={add} className="add-task">
            <input value={newTask} onChange={(e) => setNewTask(e.target.value)} placeholder="+ Add a task by hand" />
          </form>
        </section>

        <section className="card schedule-card">
          <div className="card-head">
            <span className="h">Schedule</span>
          </div>
          {blocks.length === 0 ? (
            <div className="empty">Your timed plan shows here after you press Plan my day.</div>
          ) : (
            <div className="schedule" style={{ height: (toMin(blocks.at(-1).end) - first) * PX_PER_MIN + 8 }}>
              {blocks.map((b, i) => {
                const t = byId[b.task_id]
                const top = (toMin(b.start) - first) * PX_PER_MIN
                const height = Math.max(16, (toMin(b.end) - toMin(b.start)) * PX_PER_MIN - 3)
                return (
                  <div
                    key={i}
                    className={`block ${b.kind} ${t?.done ? 'done' : ''}`}
                    style={{ top, height }}
                    onClick={() => t && toggle(t)}
                    title={t ? 'Click to tick done' : ''}
                  >
                    <span className="time">
                      {b.start}–{b.end}
                    </span>
                    <span className="block-title">{b.title}</span>
                  </div>
                )
              })}
            </div>
          )}
        </section>
      </div>
    </div>
  )
}
