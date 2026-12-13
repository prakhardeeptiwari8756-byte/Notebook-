import { CalendarIcon, CardsIcon, ChatIcon, LibraryIcon, MoonIcon, WriteIcon } from './Icons'

const NAV = [
  { label: 'Write', icon: WriteIcon, active: true },
  { label: 'Library', icon: LibraryIcon, pill: 'Day 4' },
  { label: "Today's plan", icon: CalendarIcon, pill: 'Day 5' },
  { label: 'Ask your notebook', icon: ChatIcon, pill: 'V2' },
  { label: 'Flashcards', icon: CardsIcon, pill: 'V2' },
  { label: 'Review', icon: MoonIcon, pill: 'V3', purple: true },
]

export default function Sidebar() {
  return (
    <aside className="side">
      {NAV.map(({ label, icon: Icon, active, pill, purple }) => (
        <div key={label} className={`nav ${active ? 'on' : 'soon'}`}>
          <Icon />
          {label}
          {pill && <span className={`pill ${purple ? 'purple' : 'blue'}`}>{pill}</span>}
        </div>
      ))}

      <div className="lab">Notebooks</div>
      <div className="nb current">
        <span className="dot" style={{ background: '#2F5BEA' }} />
        My notebook
        <span className="cnt">1</span>
      </div>

      <div className="grow" />
      <div className="tip">
        <b>Pen tablet tip</b>
        <br />
        When you write with a pen, Notebook switches to pen mode: the pen draws, and your mouse or fingers move the page.
      </div>
    </aside>
  )
}
