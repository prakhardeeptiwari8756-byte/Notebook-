import { useEffect, useState } from 'react'
import { api } from '../api'
import { SearchIcon } from '../components/Icons'

// Wraps each searched word in <mark> so it shows highlighted.
function Highlight({ text, words }) {
  if (!words.length || !text) return text
  const re = new RegExp(`(${words.map((w) => w.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')).join('|')})`, 'gi')
  return text.split(re).map((part, i) => (i % 2 ? <mark key={i}>{part}</mark> : part))
}

// Day 4: every page, or the pages matching a keyword search.
export default function LibraryView({ query, onQuery, onOpen }) {
  const [results, setResults] = useState(null)
  const [error, setError] = useState('')
  const [value, setValue] = useState(query)

  useEffect(() => {
    const load = query ? api.search(query).then((r) => r.results) : api.library()
    load.then(setResults).catch((e) => setError(e.message))
  }, [query])

  const words = query.toLowerCase().split(/\W+/).filter(Boolean)
  return (
    <div className="view">
      <div className="view-head">
        <h1>Library</h1>
        <p className="meta">
          Keyword search looks in page titles and typed text. Pages need <b>Convert to text</b> first to be searchable.
        </p>
        <form
          className="search big"
          onSubmit={(e) => {
            e.preventDefault()
            onQuery(value.trim())
          }}
        >
          <SearchIcon size={18} />
          <input value={value} onChange={(e) => setValue(e.target.value)} placeholder="Search words, like: newton law" />
          {query && (
            <button
              type="button"
              className="link"
              onClick={() => {
                setValue('')
                onQuery('')
              }}
            >
              Clear
            </button>
          )}
        </form>
      </div>
      {error && <div className="note yellow">{error}</div>}
      {results && (
        <div className="meta count">
          {query ? `${results.length} page${results.length === 1 ? '' : 's'} with "${query}"` : `${results.length} pages`}
        </div>
      )}
      <div className="grid">
        {results?.map((r) => (
          <button key={r.id} className="result" onClick={() => onOpen(r.notebook_id, r.id)}>
            <div className="result-top">
              <b>
                <Highlight text={r.title} words={words} />
              </b>
              <span className="pill blue">{r.notebook}</span>
            </div>
            <div className="snippet">
              {r.has_text ? <Highlight text={r.snippet} words={words} /> : <i>Not converted to text yet</i>}
            </div>
            <div className="meta">Edited {new Date(r.updated_at).toLocaleString('en-GB', { dateStyle: 'medium', timeStyle: 'short' })}</div>
          </button>
        ))}
      </div>
      {results?.length === 0 && <div className="empty">Nothing found. Try fewer or different words.</div>}
    </div>
  )
}
