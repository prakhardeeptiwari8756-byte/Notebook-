import { useEffect, useState } from 'react'
import { api } from '../api'
import { TrashIcon } from '../components/Icons'
import { isoDay } from '../lib/dates'

const GRADES = [
  { id: 'again', label: 'Again', hint: 'wrong, show again soon' },
  { id: 'hard', label: 'Hard', hint: 'right, but hard' },
  { id: 'good', label: 'Good', hint: 'right' },
  { id: 'easy', label: 'Easy', hint: 'too easy' },
]

// V2: study the cards that are due today. Cards you get wrong go to the back of
// the line and come back in this same session (and more often on later days).
export default function FlashcardsView({ notebooks, onOpen }) {
  const day = isoDay()
  const [notebookId, setNotebookId] = useState('')
  const [queue, setQueue] = useState(null)
  const [all, setAll] = useState([])
  const [shown, setShown] = useState(false)
  const [doneCount, setDoneCount] = useState(0)
  const [tab, setTab] = useState('study')

  useEffect(() => {
    const nb = notebookId || undefined
    api.dueFlashcards(day, nb).then(setQueue)
    api.listFlashcards(nb).then(setAll)
  }, [day, notebookId])

  async function grade(g) {
    const card = queue[0]
    const res = await api.reviewFlashcard(card.id, g, day)
    setShown(false)
    // Wrong -> back of the queue. Right -> out of today's queue.
    setQueue((q) => (res.due <= day ? [...q.slice(1), { ...card, ...res }] : q.slice(1)))
    if (res.due > day) setDoneCount((n) => n + 1)
  }

  async function remove(id) {
    await api.deleteFlashcard(id)
    setAll((a) => a.filter((c) => c.id !== id))
    setQueue((q) => q?.filter((c) => c.id !== id))
  }

  const card = queue?.[0]
  return (
    <div className="view">
      <div className="view-head row">
        <div>
          <h1>Flashcards</h1>
          <p className="meta">
            Make cards from any converted page (button under the typed text). Wrong answers come back sooner.
          </p>
        </div>
        <select value={notebookId} onChange={(e) => setNotebookId(e.target.value)}>
          <option value="">All notebooks</option>
          {notebooks.map((n) => (
            <option key={n.id} value={n.id}>
              {n.name}
            </option>
          ))}
        </select>
      </div>

      <div className="tabs">
        <button className={tab === 'study' ? 'on' : ''} onClick={() => setTab('study')}>
          Study ({queue?.length ?? 0} due)
        </button>
        <button className={tab === 'all' ? 'on' : ''} onClick={() => setTab('all')}>
          All cards ({all.length})
        </button>
      </div>

      {tab === 'study' &&
        (card ? (
          <div className="flashcard-wrap">
            <div className="meta">
              {doneCount} done · {queue.length} left · from{' '}
              <button className="link" onClick={() => onOpen(card.notebook_id, card.page_id)}>
                {card.page_title}
              </button>
              {card.lapses > 0 && <span className="pill yellow">missed {card.lapses}×</span>}
            </div>
            <div className="flashcard" onClick={() => setShown(true)}>
              <div className="fc-q">{card.question}</div>
              {shown ? <div className="fc-a">{card.answer}</div> : <div className="meta">Think of the answer, then click to show it.</div>}
            </div>
            {shown ? (
              <div className="grades">
                {GRADES.map((g) => (
                  <button key={g.id} className={`btn grade ${g.id}`} onClick={() => grade(g.id)} title={g.hint}>
                    {g.label}
                  </button>
                ))}
              </div>
            ) : (
              <button className="btn primary" onClick={() => setShown(true)}>
                Show answer
              </button>
            )}
          </div>
        ) : (
          <div className="empty">
            {queue === null
              ? 'Loading…'
              : doneCount
                ? `All done for today: ${doneCount} cards reviewed. Come back tomorrow.`
                : 'No cards due. Convert a page to text, then press Make flashcards.'}
          </div>
        ))}

      {tab === 'all' && (
        <div className="card-list">
          {all.map((c) => (
            <div key={c.id} className="card-row">
              <div className="grow">
                <b>{c.question}</b>
                <div className="meta">{c.answer}</div>
              </div>
              <span className="meta nowrap">
                {c.page_title} · due {c.due === day ? 'today' : c.due}
              </span>
              <button className="mini" onClick={() => remove(c.id)} title="Delete card">
                <TrashIcon size={14} />
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
