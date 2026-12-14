import { useState } from 'react'
import { PlusIcon, SearchIcon } from './Icons'

const SAVE_TEXT = {
  saved: 'Saved',
  unsaved: 'Not saved yet…',
  saving: 'Saving…',
  error: 'Not saved: is the backend running?',
}

// The page title is an input: click it, type a new name, press Enter.
function PageTitle({ page, onRename }) {
  const [value, setValue] = useState(page.title)

  function commit() {
    const title = value.trim()
    if (title && title !== page.title) onRename(page.id, title)
    else setValue(page.title)
  }

  return (
    <input
      className="title-input"
      value={value}
      onChange={(e) => setValue(e.target.value)}
      onBlur={commit}
      onKeyDown={(e) => e.key === 'Enter' && e.currentTarget.blur()}
      title="Rename this page"
    />
  )
}

// Day 4: type words and press Enter to search every page's typed text.
function SearchBox({ query, onSearch }) {
  const [value, setValue] = useState(query)
  return (
    <form
      className="search"
      onSubmit={(e) => {
        e.preventDefault()
        onSearch(value.trim())
      }}
    >
      <SearchIcon size={18} />
      <input value={value} onChange={(e) => setValue(e.target.value)} placeholder="Search your handwriting…" />
      <span className="kbd">Enter</span>
    </form>
  )
}

const TITLES = {
  library: 'Library',
  plan: "Today's plan",
  ask: 'Ask your notebook',
  cards: 'Flashcards',
  review: 'Review & insights',
}

export default function TopBar({ view, notebook, page, saveState, query, onSearch, onNewPage, onRenamePage }) {
  return (
    <header className="top">
      <div className="logo">notebook</div>
      {view === 'write' ? (
        <div className="crumbs">
          {notebook?.name ?? '…'} &nbsp;/&nbsp;
          {/* key: a new page or new title gives a fresh input with the right text */}
          {page && <PageTitle key={`${page.id}:${page.title}`} page={page} onRename={onRenamePage} />}
          <span className={`save ${saveState}`}>{SAVE_TEXT[saveState]}</span>
        </div>
      ) : (
        <div className="crumbs">
          <b>{TITLES[view]}</b>
        </div>
      )}
      <div className="grow" />
      <SearchBox key={query} query={query} onSearch={onSearch} />
      <div className="grow" />
      <button className="btn" onClick={onNewPage} disabled={!notebook}>
        <PlusIcon size={18} />
        New page
      </button>
      <div className="avatar">Y</div>
    </header>
  )
}
