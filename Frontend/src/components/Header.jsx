import { Activity, Factory, History, Map as MapIcon, Radar, RefreshCw } from 'lucide-react'
import { formatRelative } from '../lib/detections'

const VIEWS = [
  { id: 'live', label: 'Live Operational Map', icon: MapIcon },
  { id: 'archive', label: 'Detection Archive', icon: History },
  { id: 'routine', label: 'Industrial Sources', icon: Factory },
]

export default function Header({ activeView, onViewChange, status, error, health, detectionCount, onRefresh }) {
  const connection =
    status === 'loading'
      ? { className: 'muted-pill', text: 'Connecting to API…' }
      : status === 'error'
        ? { className: 'error-pill', text: `API error: ${error}` }
        : { className: 'live-pill', text: 'API connected' }

  const dateRange =
    health?.first_date && health?.last_date ? `${health.first_date} → ${health.last_date}` : null

  return (
    <header className="topbar">
      <div className="brand-wrap">
        <div className="brand-mark">
          <Radar size={16} />
        </div>
        <div className="brand-copy">
          <div className="eyebrow">NTRO • SIH 2026</div>
          <h1>Thermal Anomaly Command Console - Gujarat</h1>
        </div>
      </div>

      <div className="header-right">
        <div className="view-toggle" role="tablist" aria-label="Dashboard views">
          {VIEWS.map(({ id, label, icon: Icon }) => (
            <button
              key={id}
              type="button"
              role="tab"
              aria-selected={activeView === id}
              className={`view-tab ${activeView === id ? 'active' : ''}`}
              onClick={() => onViewChange(id)}
            >
              <Icon size={14} />
              {label}
            </button>
          ))}
        </div>

        <div className="status-cluster">
          <div className={`status-pill ${connection.className}`} title={error || undefined}>
            {status !== 'error' && <span className="live-dot" />}
            {connection.text}
          </div>
          {(status === 'ready' || detectionCount > 0) && (
            <div className="status-pill muted-pill">
              <Activity size={14} />
              {detectionCount} detections{dateRange ? ` • ${dateRange}` : ''}
            </div>
          )}
          {health?.data_updated_at && (
            <div className="status-pill muted-pill" title={health.data_updated_at}>
              Data updated {formatRelative(health.data_updated_at)}
            </div>
          )}
          <button type="button" className="status-pill muted-pill refresh-pill" onClick={onRefresh}>
            <RefreshCw size={13} />
            Refresh
          </button>
        </div>
      </div>
    </header>
  )
}
