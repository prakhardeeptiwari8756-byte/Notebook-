import { PlusIcon, SearchIcon, TextIcon } from './Icons'

export default function TopBar() {
  return (
    <header className="top">
      <div className="logo">notebook</div>
      <div className="crumbs">
        My notebook &nbsp;/&nbsp; <b>Page 1</b> &nbsp;·&nbsp; saved in this browser
      </div>
      <div className="grow" />
      <div className="search" title="Search arrives on Day 4">
        <SearchIcon size={18} />
        Search your handwriting…
        <span className="kbd">Day 4</span>
      </div>
      <div className="grow" />
      <button className="btn" disabled title="Multiple pages arrive on Day 2">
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
