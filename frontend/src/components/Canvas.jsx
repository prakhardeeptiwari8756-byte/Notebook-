import { useEffect, useState } from 'react'
import { DefaultColorStyle, Tldraw, getSnapshot, useEditor, useValue } from 'tldraw'
import { api } from '../api'
import { EraserIcon, HighlighterIcon, LassoIcon, PenIcon, TextIcon, UndoIcon } from './Icons'

const TOOLS = [
  { id: 'draw', label: 'Pen', icon: PenIcon },
  { id: 'highlight', label: 'Highlighter', icon: HighlighterIcon },
  { id: 'eraser', label: 'Eraser', icon: EraserIcon },
  { id: 'select', label: 'Select', icon: LassoIcon },
  { id: 'text', label: 'Text', icon: TextIcon },
]

// tldraw color names, with the swatch shown in our toolbar.
const COLORS = [
  { id: 'black', swatch: '#F3F4F6' },
  { id: 'blue', swatch: '#5B83F5' },
  { id: 'orange', swatch: '#F08A4B' },
]

function Toolbar() {
  const editor = useEditor()
  const toolId = useValue('tool', () => editor.getCurrentToolId(), [editor])
  const color = useValue('color', () => editor.getStyleForNextShape(DefaultColorStyle), [editor])
  const zoom = useValue('zoom', () => Math.round(editor.getZoomLevel() * 100), [editor])

  return (
    <div className="tool" onPointerDown={(e) => e.stopPropagation()}>
      {TOOLS.map(({ id, label, icon: Icon }) => (
        <button
          key={id}
          className={`tb ${toolId === id ? 'on' : ''}`}
          title={label}
          onClick={() => editor.setCurrentTool(id)}
        >
          <Icon size={22} />
        </button>
      ))}
      <span className="sep" />
      {COLORS.map(({ id, swatch }) => (
        <button
          key={id}
          className={`sw ${color === id ? 'on' : ''}`}
          style={{ background: swatch }}
          title={id}
          onClick={() => {
            editor.setStyleForNextShapes(DefaultColorStyle, id)
            editor.setStyleForSelectedShapes(DefaultColorStyle, id)
          }}
        />
      ))}
      <span className="sep" />
      <button className="tb" title="Undo" onClick={() => editor.undo()}>
        <UndoIcon size={22} />
      </button>
      <button className="zoom" title="Reset zoom" onClick={() => editor.resetZoom()}>
        {zoom}%
      </button>
    </div>
  )
}

const SAVE_DELAY_MS = 800 // wait until you pause writing, then save

// One open page. `key={page.id}` (below) makes React build a fresh editor for
// every page, so switching pages never mixes drawings.
function PageEditor({ page, onSaveState }) {
  function handleMount(editor) {
    editor.updateInstanceState({ isGridMode: true })
    editor.setCurrentTool('draw')

    let timer = null
    const save = (keepalive = false) => {
      timer = null
      // getSnapshot turns everything on the page into plain JSON.
      // We keep only `document` (the strokes); `session` is things like zoom.
      const { document } = getSnapshot(editor.store)
      onSaveState('saving')
      api
        .savePage(page.id, { drawing: { document } }, keepalive)
        .then(() => onSaveState('saved'))
        .catch(() => onSaveState('error'))
    }

    // Called on every change YOU make to the page (not on loading it).
    const stopListening = editor.store.listen(
      () => {
        onSaveState('unsaved')
        clearTimeout(timer)
        timer = setTimeout(save, SAVE_DELAY_MS)
      },
      { source: 'user', scope: 'document' },
    )

    // If a save is still waiting, do it now (when you switch page or close the tab).
    const flush = (keepalive) => {
      if (timer) {
        clearTimeout(timer)
        save(keepalive)
      }
    }
    const onClose = () => flush(true)
    window.addEventListener('beforeunload', onClose)

    // tldraw calls this "clean up" function when the editor goes away.
    return () => {
      stopListening()
      window.removeEventListener('beforeunload', onClose)
      flush(false)
    }
  }

  return (
    <Tldraw
      snapshot={page.drawing ?? undefined}
      licenseKey={import.meta.env.VITE_TLDRAW_LICENSE_KEY || undefined}
      hideUi
      components={{ InFrontOfTheCanvas: Toolbar }}
      onMount={handleMount}
    />
  )
}

// Loads the page from the backend (SQLite), then shows it.
export default function Canvas({ pageId, onSaveState }) {
  const [page, setPage] = useState(null)
  const [error, setError] = useState(null) // { pageId, message }

  useEffect(() => {
    let current = true // ignore late answers if you already clicked another page
    api
      .getPage(pageId)
      .then((p) => current && setPage(p))
      .catch((e) => current && setError({ pageId, message: e.message }))
    return () => {
      current = false
    }
  }, [pageId])

  if (error?.pageId === pageId) return <div className="paper loading">Could not open the page: {error.message}</div>
  if (!page || page.id !== pageId) return <div className="paper loading">Opening page…</div>
  return (
    <div className="paper">
      <PageEditor key={page.id} page={page} onSaveState={onSaveState} />
    </div>
  )
}
