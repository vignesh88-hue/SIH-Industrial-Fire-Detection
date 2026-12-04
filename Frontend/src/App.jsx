import { useMemo, useState } from 'react'
import Header from './components/Header'
import LiveView from './components/LiveView'
import ArchiveView from './components/ArchiveView'
import RoutineView from './components/RoutineView'
import StateMessage from './components/StateMessage'
import { useDetections } from './hooks/useDetections'
import { toIncident } from './lib/detections'
import './App.css'

const VIEWS = {
  live: LiveView,
  archive: ArchiveView,
  routine: RoutineView,
}

function App() {
  const [activeView, setActiveView] = useState('live')
  const { detections, health, status, error, reload } = useDetections()

  const incidents = useMemo(() => detections.map(toIncident), [detections])

  const View = VIEWS[activeView]
  const hasData = incidents.length > 0

  let content
  if (!hasData && status === 'loading') {
    content = <StateMessage kind="loading" title="Loading detections…" message="Connecting to the detection API." />
  } else if (!hasData && status === 'error') {
    content = <StateMessage kind="error" title="Could not load detections" message={error} onRetry={reload} />
  } else if (!hasData) {
    content = (
      <StateMessage
        kind="empty"
        title="No detections"
        message="The pipeline found no thermal detections in the current window."
        onRetry={reload}
      />
    )
  } else {
    content = <View incidents={incidents} />
  }

  return (
    <div className="app-shell">
      <Header
        activeView={activeView}
        onViewChange={setActiveView}
        status={status}
        error={error}
        health={health}
        detectionCount={incidents.length}
        onRefresh={reload}
      />
      {content}
    </div>
  )
}

export default App
