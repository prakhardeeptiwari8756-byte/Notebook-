import Canvas from './components/Canvas'
import RightPanel from './components/RightPanel'
import Sidebar from './components/Sidebar'
import TopBar from './components/TopBar'

export default function App() {
  return (
    <div className="app">
      <TopBar />
      <div className="main">
        <Sidebar />
        <main className="center">
          <Canvas />
        </main>
        <RightPanel />
      </div>
    </div>
  )
}
