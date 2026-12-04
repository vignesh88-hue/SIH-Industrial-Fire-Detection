import { lazy, Suspense } from 'react'
import { HashRouter, Navigate, Route, Routes } from 'react-router-dom'
import DataProvider from './data/DataProvider'
import Layout from './components/Layout'
import Overview from './pages/Overview'
import Alerts from './pages/Alerts'
import Sites from './pages/Sites'
import Archive from './pages/Archive'
import Methodology from './pages/Methodology'
import StateMessage from './components/StateMessage'

// The map (Leaflet) is the heaviest view; load it on demand.
const MapPage = lazy(() => import('./pages/MapPage'))

// HashRouter: works on any static host (no server rewrite rules needed for deep links).
export default function App() {
  return (
    <DataProvider>
      <HashRouter>
        <Routes>
          <Route element={<Layout />}>
            <Route index element={<Overview />} />
            <Route
              path="map"
              element={
                <Suspense fallback={<StateMessage kind="loading" title="Loading map…" />}>
                  <MapPage />
                </Suspense>
              }
            />
            <Route path="alerts" element={<Alerts />} />
            <Route path="sites" element={<Sites />} />
            <Route path="archive" element={<Archive />} />
            <Route path="methodology" element={<Methodology />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Route>
        </Routes>
      </HashRouter>
    </DataProvider>
  )
}
