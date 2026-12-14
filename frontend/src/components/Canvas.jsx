import { createContext, useContext, useEffect, useState } from 'react'
import { Box, DefaultColorStyle, Tldraw, getSnapshot, useEditor, useValue } from 'tldraw'
import { api } from '../api'
import { isoDay } from '../lib/dates'
import { EraserIcon, HighlighterIcon, LassoIcon, PenIcon, SparkIcon, TextIcon, UndoIcon } from './Icons'

// The toolbar is drawn by tldraw (InFrontOfTheCanvas), so it can't get props from us
// directly. A React "context" hands it the page id and callbacks instead.
const PageContext = createContext(null)

// "Explain this" (V3): circle a part with the pen, select the circle, press Explain.
// If you selected one pen stroke, we explain everything inside its box (the circled part).
// If you selected several things, we explain those.
async function explainSelection(editor, pageId, onExplained) {
  const selected = editor.getSelectedShapes()
  if (!selected.length) return
  let bounds = Box.Common(selected.map((s) => editor.getShapePageBounds(s)).filter(Boolean))
  bounds = bounds.clone().expandBy(12)
  const ids = [...editor.getCurrentPageShapeIds()]
  onExplained({ loading: true })
  try {
    const { blob } = await editor.toImage(ids, { format: 'png', bounds, background: true, scale: 2 })
    const res = await api.explain(blob, pageId)
    onExplained(res)
  } catch (e) {
    onExplained({ error: e.message })
  }
}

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
  const hasSelection = useValue('selection', () => editor.getSelectedShapeIds().length > 0, [editor])
  const { pageId, onExplained } = useContext(PageContext)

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
      {hasSelection && (
        <button className="explain" onClick={() => explainSelection(editor, pageId, onExplained)}>
          <SparkIcon size={18} /> Explain this
        </button>
      )}
    </div>
  )
}

const SAVE_DELAY_MS = 800 // wait until you pause writing, then save

// One open page. `key={page.id}` (below) makes React build a fresh editor for
// every page, so switching pages never mixes drawings.
function PageEditor({ page, onSaveState, onEditor, onExplained }) {
  function handleMount(editor) {
    editor.updateInstanceState({ isGridMode: true })
    editor.setCurrentTool('draw')
    onEditor(editor)

    // Study time: count the gaps between your changes, but ignore gaps over 1 minute
    // (you were away). Sent with each save, summed per day in the backend.
    let activeMs = 0
    let lastChange = 0

    let timer = null
    const save = (keepalive = false) => {
      timer = null
      // getSnapshot turns everything on the page into plain JSON.
      // We keep only `document` (the strokes); `session` is things like zoom.
      const { document } = getSnapshot(editor.store)
      const active_seconds = Math.round(activeMs / 1000)
      activeMs = 0
      onSaveState('saving')
      api
        .savePage(page.id, { drawing: { document }, active_seconds, day: isoDay() }, keepalive)
        .then(() => onSaveState('saved'))
        .catch(() => onSaveState('error'))
    }

    // Called on every change YOU make to the page (not on loading it).
    const stopListening = editor.store.listen(
      () => {
        const now = Date.now()
        if (lastChange && now - lastChange < 60_000) activeMs += now - lastChange
        lastChange = now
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
      onEditor(null)
      stopListening()
      window.removeEventListener('beforeunload', onClose)
      flush(false)
    }
  }

  return (
    <PageContext.Provider value={{ pageId: page.id, onExplained }}>
    <Tldraw
      snapshot={page.drawing ?? undefined}
      licenseKey={import.meta.env.VITE_TLDRAW_LICENSE_KEY || undefined}
      hideUi
      components={{ InFrontOfTheCanvas: Toolbar }}
      onMount={handleMount}
    />
    </PageContext.Provider>
  )
}

// Loads the page from the backend (SQLite), then shows it.
export default function Canvas({ pageId, onSaveState, onLoaded, onEditor, onExplained }) {
  const [page, setPage] = useState(null)
  const [error, setError] = useState(null) // { pageId, message }

  useEffect(() => {
    let current = true // ignore late answers if you already clicked another page
    api
      .getPage(pageId)
      .then((p) => {
        if (!current) return
        setPage(p)
        onLoaded(p)
      })
      .catch((e) => current && setError({ pageId, message: e.message }))
    return () => {
      current = false
    }
    // onLoaded is left out on purpose: we only want to reload when the page changes.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pageId])

  if (error?.pageId === pageId) return <div className="paper loading">Could not open the page: {error.message}</div>
  if (!page || page.id !== pageId) return <div className="paper loading">Opening page…</div>
  return (
    <div className="paper">
      <PageEditor key={page.id} page={page} onSaveState={onSaveState} onEditor={onEditor} onExplained={onExplained} />
    </div>
  )
}
