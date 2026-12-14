import { useState } from 'react'
import { CalendarIcon, CardsIcon, ChatIcon, LibraryIcon, MoonIcon, PlusIcon, TrashIcon, WriteIcon } from './Icons'
import PenCheck from './PenCheck'

// Each nav item switches the "view" in App.jsx.
const NAV = [
  { id: 'write', label: 'Write', icon: WriteIcon },
  { id: 'library', label: 'Library', icon: LibraryIcon },
  { id: 'plan', label: "Today's plan", icon: CalendarIcon },
  { id: 'ask', label: 'Ask your notebook', icon: ChatIcon },
  { id: 'cards', label: 'Flashcards', icon: CardsIcon },
  { id: 'review', label: 'Review & insights', icon: MoonIcon },
]

const DOTS = ['#2F5BEA', '#1F6B45', '#F08A4B', '#7C3AED', '#DB2777']

export default function Sidebar({
  view,
  onView,
  notebooks,
  notebookId,
  pages,
  pageId,
  onOpenNotebook,
  onNewNotebook,
  onOpenPage,
  onDeletePage,
}) {
  const [adding, setAdding] = useState(false)
  const [name, setName] = useState('')

  function submit(e) {
    e.preventDefault()
    if (name.trim()) onNewNotebook(name.trim())
    setName('')
    setAdding(false)
  }

  return (
    <aside className="side">
      {NAV.map(({ id, label, icon: Icon }) => (
        <button key={id} className={`nav ${view === id ? 'on' : ''}`} onClick={() => onView(id)}>
          <Icon />
          {label}
        </button>
      ))}

      <div className="lab">
        Notebooks
        <button className="mini" title="New notebook" onClick={() => setAdding(true)}>
          <PlusIcon size={14} />
        </button>
      </div>
      {notebooks.map((nb, i) => (
        <div key={nb.id}>
          <button
            className={`nb ${nb.id === notebookId ? 'current' : ''}`}
            onClick={() => onOpenNotebook(nb.id)}
          >
            <span className="dot" style={{ background: DOTS[i % DOTS.length] }} />
            {nb.name}
            <span className="cnt">{nb.page_count}</span>
          </button>
          {nb.id === notebookId && (
            <div className="pages">
              {pages.map((p) => (
                <div
                  key={p.id}
                  className={`pg ${p.id === pageId && view === 'write' ? 'on' : ''}`}
                  onClick={() => onOpenPage(p.id)}
                >
                  <span className="pg-title">{p.title}</span>
                  {p.has_text ? <span className="has-text" title="Converted to text">T</span> : null}
                  {pages.length > 1 && (
                    <button
                      className="mini del"
                      title="Delete page"
                      onClick={(e) => {
                        e.stopPropagation()
                        if (window.confirm(`Delete "${p.title}"? This can't be undone.`)) onDeletePage(p.id)
                      }}
                    >
                      <TrashIcon size={14} />
                    </button>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      ))}
      {adding && (
        <form onSubmit={submit}>
          <input
            className="nb-input"
            autoFocus
            placeholder="Notebook name, then Enter"
            value={name}
            onChange={(e) => setName(e.target.value)}
            onBlur={submit}
          />
        </form>
      )}

      <div className="grow" />
      <PenCheck />
    </aside>
  )
}
