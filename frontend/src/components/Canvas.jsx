import { DefaultColorStyle, Tldraw, useEditor, useValue } from 'tldraw'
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

export default function Canvas() {
  return (
    <div className="paper">
      <Tldraw
        // Saves the page in this browser for now. Day 2 moves pages to SQLite.
        persistenceKey="notebook-page-1"
        licenseKey={import.meta.env.VITE_TLDRAW_LICENSE_KEY || undefined}
        hideUi
        components={{ InFrontOfTheCanvas: Toolbar }}
        onMount={(editor) => {
          editor.updateInstanceState({ isGridMode: true })
          editor.setCurrentTool('draw')
        }}
      />
    </div>
  )
}
