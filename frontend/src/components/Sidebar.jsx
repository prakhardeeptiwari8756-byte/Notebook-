import { useState } from 'react'
import { CalendarIcon, CardsIcon, ChatIcon, LibraryIcon, MoonIcon, PlusIcon, TrashIcon, WriteIcon } from './Icons'
import PenCheck from './PenCheck'

const NAV = [
  { label: 'Write', icon: WriteIcon, active: true },
  { label: 'Library', icon: LibraryIcon, pill: 'Day 4' },
  { label: "Today's plan", icon: CalendarIcon, pill: 'Day 5' },
  { label: 'Ask your notebook', icon: ChatIcon, pill: 'V2' },
  { label: 'Flashcards', icon: CardsIcon, pill: 'V2' },
  { label: 'Review', icon: MoonIcon, pill: 'V3', purple: true },
]

const DOTS = ['#2F5BEA', '#1F6B45', '#F08A4B', '#7C3AED', '#DB2777']

export default function Sidebar({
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
      {NAV.map(({ label, icon: Icon, active, pill, purple }) => (
        <div key={label} className={`nav ${active ? 'on' : 'soon'}`}>
          <Icon />
          {label}
          {pill && <span className={`pill ${purple ? 'purple' : 'blue'}`}>{pill}</span>}
        </div>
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
                <div key={p.id} className={`pg ${p.id === pageId ? 'on' : ''}`} onClick={() => onOpenPage(p.id)}>
                  <span className="pg-title">{p.title}</span>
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
