import { NavLink, Outlet } from 'react-router-dom'
import {
  AlertTriangle,
  Archive,
  BookOpen,
  Factory,
  LayoutDashboard,
  Map as MapIcon,
  Radar,
  RefreshCw,
  TriangleAlert,
} from 'lucide-react'
import { useData } from '../data/context'
import { formatRelative } from '../lib/format'
import DetectionDrawer from './DetectionDrawer'
import StateMessage from './StateMessage'

const NAV = [
  { to: '/', label: 'Overview', icon: LayoutDashboard, end: true },
  { to: '/map', label: 'Live map', icon: MapIcon },
  { to: '/alerts', label: 'Alert queue', icon: AlertTriangle, countKey: true },
  { to: '/sites', label: 'Industrial sites', icon: Factory },
  { to: '/archive', label: 'Archive', icon: Archive },
  { to: '/methodology', label: 'Methodology', icon: BookOpen },
]

function ConnectionStatus() {
  const { status, error, health, refreshing, reload } = useData()

  const label =
    status === 'loading' ? 'Connecting…' : status === 'error' ? 'API unreachable' : refreshing ? 'Refreshing…' : 'Live'

  return (
    <div className="topbar-status">
      <span className={`status-dot status-${status}`} aria-hidden="true" />
      <span title={error || undefined}>{label}</span>
      {health?.latest_detection_at && (
        <span className="muted" title={`Pipeline last ran ${formatRelative(health.data_updated_at)}`}>
          · latest satellite pass {formatRelative(health.latest_detection_at)}
        </span>
      )}
      <button
        type="button"
        className="icon-btn"
        onClick={reload}
        aria-label="Refresh data"
        title="Refresh data"
        disabled={refreshing}
      >
        <RefreshCw size={15} className={refreshing ? 'spin' : undefined} />
      </button>
    </div>
  )
}

export default function Layout() {
  const { status, error, detections, summary, stale, health, reload } = useData()
  const alertCount = summary ? (summary.priority?.Critical || 0) + (summary.priority?.High || 0) : null
  const hasData = detections.length > 0

  let content = <Outlet />
  if (!hasData && status === 'loading') {
    content = <StateMessage kind="loading" title="Loading detections…" message="Connecting to the detection API." />
  } else if (!hasData && status === 'error') {
    content = <StateMessage kind="error" title="Could not load detections" message={error} onRetry={reload} />
  }

  return (
    <div className="app">
      <aside className="sidebar">
        <div className="brand">
          <div className="brand-mark" aria-hidden="true">
            <Radar size={18} />
          </div>
          <div>
            <div className="brand-name">FireWatch Gujarat</div>
            <div className="brand-sub">Industrial fire intelligence</div>
          </div>
        </div>

        <nav className="nav" aria-label="Main">
          {NAV.map(({ to, label, icon: Icon, end, countKey }) => (
            <NavLink key={to} to={to} end={end} className={({ isActive }) => `nav-link ${isActive ? 'is-active' : ''}`}>
              <Icon size={17} aria-hidden="true" />
              <span>{label}</span>
              {countKey && alertCount > 0 && <span className="nav-count">{alertCount}</span>}
            </NavLink>
          ))}
        </nav>

        <div className="sidebar-foot">
          <div className="eyebrow">NTRO · SIH 2026</div>
          <p>NASA FIRMS VIIRS · OpenStreetMap · Random Forest</p>
        </div>
      </aside>

      <div className="main">
        <header className="topbar">
          <div className="topbar-title">
            Thermal anomaly monitoring · Gujarat
            {health?.first_date && (
              <span className="muted">
                {' '}
                · {health.first_date} → {health.last_date}
              </span>
            )}
          </div>
          <ConnectionStatus />
        </header>

        {stale && status !== 'loading' && (
          <div className="banner banner-warning" role="status">
            <TriangleAlert size={16} aria-hidden="true" />
            No new satellite detections since {formatRelative(health.latest_detection_at || health.data_updated_at)}.
            The automatic refresh may have stopped; check the &quot;Refresh detections&quot; workflow on GitHub.
          </div>
        )}
        {status === 'error' && hasData && (
          <div className="banner banner-error" role="alert">
            <TriangleAlert size={16} aria-hidden="true" />
            Refresh failed: {error}. Showing the last loaded data.
          </div>
        )}

        <main className="content">{content}</main>
      </div>

      <DetectionDrawer />
    </div>
  )
}
