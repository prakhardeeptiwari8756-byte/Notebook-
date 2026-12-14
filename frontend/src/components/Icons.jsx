// Simple line icons used across the app (copied from the chosen design).
const base = { fill: 'none', stroke: 'currentColor', strokeWidth: 2, strokeLinecap: 'round', strokeLinejoin: 'round' }

const Svg = ({ size = 20, children, ...rest }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" {...base} {...rest}>
    {children}
  </svg>
)

export const WriteIcon = (p) => <Svg {...p}><path d="M4 4h12a4 4 0 0 1 4 4v12H8a4 4 0 0 1-4-4z" /><path d="M8 9h8M8 13h5" /></Svg>
export const LibraryIcon = (p) => <Svg {...p}><rect x="3" y="3" width="7" height="7" rx="1.5" /><rect x="14" y="3" width="7" height="7" rx="1.5" /><rect x="3" y="14" width="7" height="7" rx="1.5" /><rect x="14" y="14" width="7" height="7" rx="1.5" /></Svg>
export const CalendarIcon = (p) => <Svg {...p}><rect x="3" y="5" width="18" height="16" rx="2" /><path d="M3 10h18M8 3v4M16 3v4" /></Svg>
export const ChatIcon = (p) => <Svg {...p}><path d="M4 5h16v11H9l-5 4z" /></Svg>
export const CardsIcon = (p) => <Svg {...p}><rect x="6" y="3" width="14" height="14" rx="2" /><path d="M4 7v12a2 2 0 0 0 2 2h10" /></Svg>
export const MoonIcon = (p) => <Svg {...p}><path d="M20 14A8 8 0 1 1 10 4a6 6 0 0 0 10 10z" /></Svg>
export const SearchIcon = (p) => <Svg {...p}><circle cx="11" cy="11" r="7" /><path d="M20 20l-4-4" /></Svg>
export const PlusIcon = (p) => <Svg {...p}><path d="M12 5v14M5 12h14" /></Svg>
export const TextIcon = (p) => <Svg {...p}><path d="M4 7V5h16v2M9 19h6M12 5v14" /></Svg>
export const PenIcon = (p) => <Svg {...p}><path d="M4 20l4-1L19 8l-3-3L5 16z" /></Svg>
export const HighlighterIcon = (p) => <Svg {...p}><path d="M9 15l-3 5h6l1-2M9 15l7-11 4 3-7 11z" /></Svg>
export const EraserIcon = (p) => <Svg {...p}><path d="M8 20h12M5 15l9-9 5 5-9 9H8z" /></Svg>
export const LassoIcon = (p) => <Svg {...p} strokeDasharray="3 3"><ellipse cx="12" cy="10" rx="8" ry="6" /></Svg>
export const UndoIcon = (p) => <Svg {...p}><path d="M9 7L4 12l5 5M4 12h11a5 5 0 0 1 0 10h-2" /></Svg>
export const SparkIcon = (p) => <Svg {...p}><path d="M12 3v4M12 17v4M3 12h4M17 12h4M6 6l2.5 2.5M15.5 15.5L18 18M6 18l2.5-2.5M15.5 8.5L18 6" /></Svg>
export const TrashIcon = (p) => <Svg {...p}><path d="M4 7h16M10 11v6M14 11v6M6 7l1 13h10l1-13M9 7V4h6v3" /></Svg>
