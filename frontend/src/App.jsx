import { useCallback, useEffect, useRef, useState } from 'react'
import { api } from './api'
import Canvas from './components/Canvas'
import RightPanel from './components/RightPanel'
import Sidebar from './components/Sidebar'
import TopBar from './components/TopBar'
import AskView from './views/AskView'
import FlashcardsView from './views/FlashcardsView'
import LibraryView from './views/LibraryView'
import PlannerView from './views/PlannerView'
import ReviewView from './views/ReviewView'

// App is the "brain" of the screen. It remembers which screen (view), notebook and
// page are open, asks the backend for lists, and passes that down to the parts.
// Data flows DOWN as props; changes flow UP through the on... functions.
export default function App() {
  const [view, setView] = useState('write') // write | library | plan | ask | cards | review
  const [notebooks, setNotebooks] = useState([])
  const [notebookId, setNotebookId] = useState(null)
  const [pages, setPages] = useState([])
  const [pageId, setPageId] = useState(null)
  const [pageText, setPageText] = useState(null) // { id, text }: typed text of the open page
  const [saveState, setSaveState] = useState('saved') // saved | unsaved | saving | error
  const [error, setError] = useState('')
  const [query, setQuery] = useState('') // keyword search, shown in the Library
  const [explanation, setExplanation] = useState(null) // "Explain this" result
  const editorRef = useRef(null) // the tldraw editor of the open page
  const wantedPage = useRef(null) // page to open once its notebook's pages have loaded

  const refreshNotebooks = useCallback(() => api.listNotebooks().then(setNotebooks), [])

  // 1. On start: load the notebooks and open the first one.
  useEffect(() => {
    api
      .listNotebooks()
      .then((list) => {
        setNotebooks(list)
        setNotebookId((id) => id ?? list[0]?.id ?? null)
      })
      .catch(() => setError('Backend is not running. Start it on port 8000, then refresh this page.'))
  }, [])

  // 2. When the notebook changes: load its pages and open the first (or the wanted) one.
  useEffect(() => {
    if (notebookId == null) return
    api.listPages(notebookId).then((list) => {
      setPages(list)
      const wanted = list.find((p) => p.id === wantedPage.current)
      wantedPage.current = null
      setPageId(wanted?.id ?? list[0]?.id ?? null)
    })
  }, [notebookId])

  const refreshPages = useCallback(() => {
    if (notebookId != null) api.listPages(notebookId).then(setPages)
  }, [notebookId])

  // Open any page from anywhere (Library, Ask citations, Flashcards).
  function openPage(nbId, pgId) {
    setView('write')
    if (nbId === notebookId) setPageId(pgId)
    else {
      wantedPage.current = pgId
      setNotebookId(nbId)
    }
  }

  async function newPage() {
    const page = await api.createPage(notebookId)
    setPages((list) => [...list, page])
    setPageId(page.id)
    setView('write')
    refreshNotebooks()
  }

  async function newNotebook(name) {
    const nb = await api.createNotebook(name)
    await refreshNotebooks()
    setNotebookId(nb.id)
    setView('write')
  }

  async function renamePage(id, title) {
    const saved = await api.savePage(id, { title })
    setPages((list) => list.map((p) => (p.id === id ? { ...p, title: saved.title } : p)))
  }

  async function deletePage(id) {
    try {
      await api.deletePage(id)
    } catch (e) {
      setError(e.message)
      return
    }
    const rest = pages.filter((p) => p.id !== id)
    setPages(rest)
    if (id === pageId) setPageId(rest[0]?.id ?? null)
    refreshNotebooks()
  }

  function search(q) {
    setQuery(q)
    setView('library')
  }

  const notebook = notebooks.find((n) => n.id === notebookId)
  const page = pages.find((p) => p.id === pageId)

  let center
  if (view === 'library') center = <LibraryView query={query} onQuery={setQuery} onOpen={openPage} />
  else if (view === 'plan') center = <PlannerView />
  else if (view === 'ask') center = <AskView onOpen={openPage} />
  else if (view === 'cards') center = <FlashcardsView notebooks={notebooks} onOpen={openPage} />
  else if (view === 'review') center = <ReviewView />
  else
    center =
      pageId != null && (
        <Canvas
          pageId={pageId}
          onSaveState={setSaveState}
          onLoaded={(p) => {
            setPageText({ id: p.id, text: p.text ?? '' })
            setExplanation(null)
          }}
          onEditor={(editor) => (editorRef.current = editor)}
          onExplained={setExplanation}
          onError={setError}
        />
      )

  return (
    <div className="app">
      <TopBar
        view={view}
        notebook={notebook}
        page={page}
        saveState={saveState}
        query={query}
        onSearch={search}
        onNewPage={newPage}
        onRenamePage={renamePage}
      />
      <div className="main">
        <Sidebar
          view={view}
          onView={setView}
          notebooks={notebooks}
          notebookId={notebookId}
          pages={pages}
          pageId={pageId}
          onOpenNotebook={(id) => {
            setNotebookId(id)
            setView('write')
          }}
          onNewNotebook={newNotebook}
          onOpenPage={(id) => {
            setPageId(id)
            setView('write')
          }}
          onDeletePage={deletePage}
        />
        <main className={`center ${view === 'write' ? '' : 'wide'}`}>
          {error && (
            <div className="banner" onClick={() => setError('')} title="Click to close">
              {error}
            </div>
          )}
          {center}
        </main>
        {view === 'write' && (
          <RightPanel
            pageId={pageId}
            // Only once the open page has loaded, so the card starts with the right text
            text={pageText?.id === pageId ? pageText.text : null}
            onText={(text) => setPageText({ id: pageId, text })}
            editorRef={editorRef}
            explanation={explanation}
            onCloseExplanation={() => setExplanation(null)}
            onConverted={refreshPages}
            onError={setError}
            onView={setView}
          />
        )}
      </div>
    </div>
  )
}
