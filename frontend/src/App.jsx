import { useCallback, useEffect, useState } from 'react'
import { api } from './api'
import Canvas from './components/Canvas'
import RightPanel from './components/RightPanel'
import Sidebar from './components/Sidebar'
import TopBar from './components/TopBar'

// App is the "brain" of the screen. It remembers which notebook and page are open,
// asks the backend for lists, and passes that down to the parts that draw the screen.
export default function App() {
  const [notebooks, setNotebooks] = useState([])
  const [notebookId, setNotebookId] = useState(null)
  const [pages, setPages] = useState([])
  const [pageId, setPageId] = useState(null)
  const [saveState, setSaveState] = useState('saved') // 'saved' | 'saving' | 'error'
  const [error, setError] = useState('')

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

  // 2. When the notebook changes: load its pages and open the first one.
  useEffect(() => {
    if (notebookId == null) return
    api.listPages(notebookId).then((list) => {
      setPages(list)
      setPageId(list[0]?.id ?? null)
    })
  }, [notebookId])

  async function newPage() {
    const page = await api.createPage(notebookId)
    setPages((list) => [...list, page])
    setPageId(page.id)
    refreshNotebooks()
  }

  async function newNotebook(name) {
    const nb = await api.createNotebook(name)
    await refreshNotebooks()
    setNotebookId(nb.id)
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

  const notebook = notebooks.find((n) => n.id === notebookId)
  const page = pages.find((p) => p.id === pageId)

  return (
    <div className="app">
      <TopBar
        notebook={notebook}
        page={page}
        saveState={saveState}
        onNewPage={newPage}
        onRenamePage={renamePage}
      />
      <div className="main">
        <Sidebar
          notebooks={notebooks}
          notebookId={notebookId}
          pages={pages}
          pageId={pageId}
          onOpenNotebook={setNotebookId}
          onNewNotebook={newNotebook}
          onOpenPage={setPageId}
          onDeletePage={deletePage}
        />
        <main className="center">
          {error && (
            <div className="banner" onClick={() => setError('')}>
              {error}
            </div>
          )}
          {pageId != null && <Canvas pageId={pageId} onSaveState={setSaveState} />}
        </main>
        <RightPanel />
      </div>
    </div>
  )
}
