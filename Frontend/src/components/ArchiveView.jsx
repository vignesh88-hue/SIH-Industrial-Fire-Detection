import { useEffect, useMemo, useState } from 'react'
import { BrainCircuit, Search } from 'lucide-react'
import { formatKm, formatNumber } from '../lib/detections'
import StateMessage from './StateMessage'

const RISK_FILTERS = ['All', 'High', 'Moderate', 'Low']
const CLASS_FILTERS = ['All', 'Industrial', 'Other']
const PAGE_SIZE = 100

function riskClass(risk) {
  return `risk-badge risk-${String(risk).toLowerCase()}`
}

function classBadge(incident) {
  return incident.isIndustrial ? 'type-badge type-industrial-flare' : 'type-badge type-other'
}

function DetailModal({ incident, onClose }) {
  useEffect(() => {
    const handleKeyDown = (event) => {
      if (event.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [onClose])

  const raw = incident.raw
  const fields = [
    ['Detection ID', incident.id],
    ['Detected at', incident.timestamp],
    ['Latitude', `${incident.lat.toFixed(5)}°N`],
    ['Longitude', `${incident.lng.toFixed(5)}°E`],
    ['Fire radiative power', `${incident.frp.toFixed(2)} MW`],
    ['Brightness (I4 / I5)', `${formatNumber(raw.bright_ti4, 1)} K / ${formatNumber(raw.bright_ti5, 1)} K`],
    ['Active days (30 d)', incident.activeDays],
    ['Detections (30 d)', raw.total_detections_30d ?? '—'],
    ['Max FRP (30 d)', `${formatNumber(raw.max_frp_30d)} MW`],
    ['Active days (7 d)', incident.recentActiveDays],
    ['Nearest industrial area', formatKm(raw.nearest_industrial_km)],
    ['Nearest power plant', formatKm(raw.nearest_power_plant_km)],
    ['Nearest storage tank', formatKm(raw.nearest_storage_tank_km)],
    ['Nearest chimney', formatKm(raw.nearest_chimney_km)],
    ['Storage tanks / chimneys / substations (2 km)',
      `${raw.storage_tank_count_2km ?? '—'} / ${raw.chimney_count_2km ?? '—'} / ${raw.substation_count_2km ?? '—'}`],
    ['Day / night', raw.daynight === 'D' ? 'Day' : raw.daynight === 'N' ? 'Night' : '—'],
  ]

  return (
    <div className="archive-modal-backdrop" onClick={onClose}>
      <div
        className="archive-modal"
        role="dialog"
        aria-modal="true"
        aria-label={`Detection ${incident.id}`}
        onClick={(event) => event.stopPropagation()}
      >
        <div className="archive-modal-header">
          <div>
            <p className="panel-kicker">Detection Detail</p>
            <h3>{incident.coordinates}</h3>
          </div>
          <button type="button" className="archive-modal-close" onClick={onClose} aria-label="Close details">
            ×
          </button>
        </div>

        <div className="archive-modal-body">
          <div className="modal-summary-row">
            <span className={classBadge(incident)}>{incident.classification}</span>
            <span className={riskClass(incident.riskScore)}>{incident.riskScore} risk</span>
          </div>

          <div className="tech-badges compact-tech-badges">
            <span className="tech-badge">
              <span className="tech-label">Sensor</span>
              {incident.sensor}
            </span>
            <span className="tech-badge">
              <span className="tech-label">Industrial probability</span>
              {incident.confidence}
            </span>
          </div>

          <div className="modal-grid">
            {fields.map(([label, value]) => (
              <div key={label} className="modal-field">
                <span className="label">{label}</span>
                <strong>{value}</strong>
              </div>
            ))}
          </div>

          <div className="modal-ai-box">
            <div className="ai-header">
              <BrainCircuit size={18} />
              <span>Random Forest Assessment</span>
            </div>
            <p>{incident.summary}</p>
          </div>
        </div>
      </div>
    </div>
  )
}

export default function ArchiveView({ incidents }) {
  const [query, setQuery] = useState('')
  const [riskFilter, setRiskFilter] = useState('All')
  const [classFilter, setClassFilter] = useState('All')
  const [visibleCount, setVisibleCount] = useState(PAGE_SIZE)
  const [selected, setSelected] = useState(null)

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase()
    return incidents
      .filter((i) => riskFilter === 'All' || i.riskScore === riskFilter)
      .filter((i) => classFilter === 'All' || i.category === classFilter)
      .filter(
        (i) =>
          !q ||
          i.id.toLowerCase().includes(q) ||
          i.timestamp.toLowerCase().includes(q) ||
          i.coordinates.toLowerCase().includes(q),
      )
      .sort((a, b) => (b.detectedAt || '').localeCompare(a.detectedAt || ''))
  }, [incidents, query, riskFilter, classFilter])

  const visible = filtered.slice(0, visibleCount)

  return (
    <section className="archive-shell">
      <div className="archive-header">
        <div>
          <p className="panel-kicker">Detection Archive</p>
          <h2>Thermal Anomaly Logs ({filtered.length})</h2>
        </div>
        <div className="archive-controls">
          <label className="search-field">
            <Search size={14} />
            <input
              type="text"
              value={query}
              onChange={(event) => {
                setQuery(event.target.value)
                setVisibleCount(PAGE_SIZE)
              }}
              placeholder="Search ID, date or coordinates"
              aria-label="Search detections"
            />
          </label>

          <label className="filter-select-wrap">
            <span>Risk</span>
            <select value={riskFilter} onChange={(event) => setRiskFilter(event.target.value)}>
              {RISK_FILTERS.map((option) => (
                <option key={option} value={option}>
                  {option}
                </option>
              ))}
            </select>
          </label>

          <label className="filter-select-wrap">
            <span>Type</span>
            <select value={classFilter} onChange={(event) => setClassFilter(event.target.value)}>
              {CLASS_FILTERS.map((option) => (
                <option key={option} value={option}>
                  {option}
                </option>
              ))}
            </select>
          </label>
        </div>
      </div>

      {filtered.length === 0 ? (
        <StateMessage kind="empty" title="No matching detections" message="Try a different search or filter." />
      ) : (
        <div className="archive-table-wrap">
          <table className="archive-table">
            <thead>
              <tr>
                <th>Detection ID</th>
                <th>Coordinates</th>
                <th>Classification</th>
                <th>Detected at</th>
                <th>FRP (MW)</th>
                <th>Risk</th>
              </tr>
            </thead>
            <tbody>
              {visible.map((incident) => (
                <tr
                  key={incident.id}
                  className="archive-row"
                  onClick={() => setSelected(incident)}
                  onKeyDown={(event) => {
                    if (event.key === 'Enter' || event.key === ' ') {
                      event.preventDefault()
                      setSelected(incident)
                    }
                  }}
                  tabIndex={0}
                  role="button"
                >
                  <td>{incident.id}</td>
                  <td>
                    <div className="location-cell">
                      <div className="location-dot" />
                      <span>{incident.coordinates}</span>
                    </div>
                  </td>
                  <td>
                    <span className={classBadge(incident)}>{incident.isIndustrial ? 'Industrial' : 'Other'}</span>
                  </td>
                  <td>{incident.timestamp}</td>
                  <td>{incident.frp.toFixed(2)}</td>
                  <td>
                    <span className={riskClass(incident.riskScore)}>{incident.riskScore}</span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>

          {visibleCount < filtered.length && (
            <div className="table-footer">
              <button type="button" className="panel-button" onClick={() => setVisibleCount((n) => n + PAGE_SIZE)}>
                Show more ({filtered.length - visibleCount} remaining)
              </button>
            </div>
          )}
        </div>
      )}

      {selected && <DetailModal incident={selected} onClose={() => setSelected(null)} />}
    </section>
  )
}
