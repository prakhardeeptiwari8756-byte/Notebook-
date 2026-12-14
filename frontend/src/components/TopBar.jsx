import { useState } from 'react'
import { PlusIcon, SearchIcon, TextIcon } from './Icons'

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

export default function TopBar({ notebook, page, saveState, onNewPage, onRenamePage }) {
  return (
    <header className="top">
      <div className="logo">notebook</div>
      <div className="crumbs">
        {notebook?.name ?? '…'} &nbsp;/&nbsp;
        {/* key: a new page or new title gives a fresh input with the right text */}
        {page && <PageTitle key={`${page.id}:${page.title}`} page={page} onRename={onRenamePage} />}
        <span className={`save ${saveState}`}>{SAVE_TEXT[saveState]}</span>
      </div>
      <div className="grow" />
      <div className="search" title="Search arrives on Day 4">
        <SearchIcon size={18} />
        Search your handwriting…
        <span className="kbd">Day 4</span>
      </div>
      <div className="grow" />
      <button className="btn" onClick={onNewPage} disabled={!notebook}>
        <PlusIcon size={18} />
        New page
      </button>
      <button className="btn primary" disabled title="Handwriting to text arrives on Day 3">
        <TextIcon size={18} />
        Convert to text
      </button>
      <div className="avatar">Y</div>
    </header>
  )
}
