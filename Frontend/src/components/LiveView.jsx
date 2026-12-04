import { useEffect, useMemo, useState } from 'react'
import { MapContainer, Marker, TileLayer, useMap } from 'react-leaflet'
import L from 'leaflet'
import { AlertTriangle, BrainCircuit, Factory, Flame, MapPinned, ShieldAlert } from 'lucide-react'
import { formatKm, typePalette } from '../lib/detections'
import StateMessage from './StateMessage'

const FILTERS = [
  { label: 'All', icon: ShieldAlert, accent: 'neutral', test: () => true },
  { label: 'High Risk', icon: AlertTriangle, accent: 'red', test: (i) => i.riskScore === 'High' },
  { label: 'Industrial / Persistent', icon: Factory, accent: 'purple', test: (i) => i.isIndustrial },
  { label: 'Other Thermal', icon: Flame, accent: 'orange', test: (i) => !i.isIndustrial },
]

const MAP_CENTER = [22.3073, 72.1812]
const TELEMETRY_ITEMS = 8

// Leaflet icons are reused instead of being rebuilt for every marker on every render.
const iconCache = new Map()

function markerIcon(type, isSelected) {
  const key = `${type}-${isSelected}`
  if (iconCache.has(key)) return iconCache.get(key)

  const color = typePalette[type] || '#475569'
  const shadow = isSelected
    ? `0 0 0 6px rgba(15, 23, 42, 0.12), 0 0 0 12px ${color}22`
    : '0 0 0 4px rgba(255,255,255,0.9)'

  const icon = L.divIcon({
    className: 'custom-div-icon',
    html: `<div class="map-pin ${type === 'red' ? 'pulse' : ''} ${isSelected ? 'selected' : ''}"
      style="--pin-color:${color}; background:${color}; border-color:${color}; color:${color}; box-shadow:${shadow};"><span></span></div>`,
    iconSize: [20, 20],
    iconAnchor: [10, 10],
    popupAnchor: [0, -10],
  })
  iconCache.set(key, icon)
  return icon
}

function MapFocus({ incident, focusRequest }) {
  const map = useMap()
  // Depend on primitives (not the object) so periodic data refreshes don't re-trigger the fly-to;
  // focusRequest re-runs it when the user presses "Map focus".
  const id = incident?.id
  const lat = incident?.lat
  const lng = incident?.lng

  useEffect(() => {
    if (id === undefined) return
    map.flyTo([lat, lng], Math.max(map.getZoom(), 10), { duration: 1.1 })
  }, [map, id, lat, lng, focusRequest])

  return null
}

function TelemetryBanner({ incidents }) {
  const latest = useMemo(
    () =>
      [...incidents]
        .sort((a, b) => (b.detectedAt || '').localeCompare(a.detectedAt || ''))
        .slice(0, TELEMETRY_ITEMS),
    [incidents],
  )

  if (latest.length === 0) return null

  const packets = latest.map(
    (i) => `${i.riskScore} • ${i.coordinates} • FRP ${i.frp.toFixed(1)} MW • ${i.timestamp}`,
  )

  return (
    <div className="telemetry-banner" aria-label="Latest detections">
      <div className="telemetry-track">
        {[...packets, ...packets].map((packet, index) => (
          <span key={`${packet}-${index}`} className="telemetry-packet" aria-hidden={index >= packets.length}>
            <span className="packet-dot" />
            {packet}
          </span>
        ))}
      </div>
    </div>
  )
}

function Inspector({ incident, onFocus }) {
  if (!incident) {
    return (
      <aside className="inspector-panel">
        <StateMessage kind="empty" title="No detection selected" message="Choose a marker on the map." />
      </aside>
    )
  }

  const raw = incident.raw

  return (
    <aside className="inspector-panel">
      <div className="panel-header">
        <div>
          <p className="panel-kicker">Incident Inspector</p>
          <h2>Detection Analysis</h2>
        </div>
        <button type="button" className="panel-button" onClick={onFocus}>
          <MapPinned size={14} />
          Map focus
        </button>
      </div>

      <div className="selected-card">
        <div className="selected-meta-row">
          <span className="status-chip">{incident.riskScore} risk</span>
          <span className="time-badge">{incident.timestamp}</span>
        </div>

        <h3>{incident.title}</h3>

        <div className="details-grid">
          <div className="detail-item">
            <span className="label">Detection ID</span>
            <strong>{incident.id}</strong>
          </div>
          <div className="detail-item">
            <span className="label">Coordinates</span>
            <strong>{incident.coordinates}</strong>
          </div>
          <div className="detail-item">
            <span className="label">Infrastructure</span>
            <strong>{incident.infrastructure}</strong>
          </div>
          <div className="detail-item">
            <span className="label">Storage tanks within 2 km</span>
            <strong>{raw.storage_tank_count_2km ?? '—'}</strong>
          </div>
        </div>
      </div>

      <div className="ai-card">
        <div className="ai-header">
          <BrainCircuit size={18} />
          <span>Random Forest Assessment</span>
        </div>
        <p>{incident.summary}</p>
      </div>

      <div className="tech-badges">
        <span className="tech-badge">
          <span className="tech-label">Sensor</span>
          {incident.sensor}
        </span>
        <span className="tech-badge">
          <span className="tech-label">Industrial probability</span>
          {incident.confidence}
        </span>
        <span className="tech-badge">
          <span className="tech-label">Power plant</span>
          {formatKm(raw.nearest_power_plant_km)}
        </span>
      </div>

      <div className="signal-grid">
        <div className="signal-box">
          <span className="signal-label">Fire radiative power</span>
          <strong>{incident.frp.toFixed(2)} MW</strong>
        </div>
        <div className="signal-box">
          <span className="signal-label">Active days (30 d / 7 d)</span>
          <strong>
            {incident.activeDays} / {incident.recentActiveDays}
          </strong>
        </div>
      </div>
    </aside>
  )
}

export default function LiveView({ incidents }) {
  const [activeFilter, setActiveFilter] = useState('All')
  const [selectedId, setSelectedId] = useState(null)
  const [focusRequest, setFocusRequest] = useState(0)

  const filtered = useMemo(() => {
    const filter = FILTERS.find((f) => f.label === activeFilter) || FILTERS[0]
    return incidents.filter(filter.test)
  }, [activeFilter, incidents])

  const counts = useMemo(
    () => Object.fromEntries(FILTERS.map((f) => [f.label, incidents.filter(f.test).length])),
    [incidents],
  )

  // Keep the selection inside the current filter; otherwise fall back to the first match.
  const selected = filtered.find((i) => i.id === selectedId) ?? filtered[0] ?? null

  return (
    <>
      <TelemetryBanner incidents={incidents} />

      <main className="dashboard-layout">
        <section className="map-card">
          <div className="toolbar">
            {FILTERS.map(({ label, icon: Icon, accent }) => (
              <button
                key={label}
                type="button"
                className={`filter-btn ${activeFilter === label ? 'active' : ''}`}
                data-accent={accent}
                aria-pressed={activeFilter === label}
                onClick={() => setActiveFilter(label)}
              >
                <span className={`filter-dot ${accent}`} aria-hidden="true" />
                <Icon size={15} />
                {label} ({counts[label]})
              </button>
            ))}
          </div>

          <div className="map-wrap">
            <MapContainer center={MAP_CENTER} zoom={7} zoomControl={false} scrollWheelZoom className="map-instance">
              <TileLayer
                attribution="&copy; OpenStreetMap contributors"
                url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
              />

              <MapFocus incident={selected} focusRequest={focusRequest} />

              {filtered.map((incident) => {
                const isSelected = incident.id === selected?.id
                return (
                  <Marker
                    key={incident.id}
                    position={[incident.lat, incident.lng]}
                    icon={markerIcon(incident.type, isSelected)}
                    title={`${incident.riskScore} • ${incident.timestamp}`}
                    eventHandlers={{ click: () => setSelectedId(incident.id) }}
                    zIndexOffset={isSelected ? 1000 : 0}
                  />
                )
              })}
            </MapContainer>
          </div>
        </section>

        <Inspector incident={selected} onFocus={() => setFocusRequest((n) => n + 1)} />
      </main>
    </>
  )
}
