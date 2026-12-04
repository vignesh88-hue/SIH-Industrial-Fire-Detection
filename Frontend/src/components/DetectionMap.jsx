import { useEffect, useMemo, useState } from 'react'
import { MapContainer, Marker, TileLayer, Tooltip, useMap } from 'react-leaflet'
import MarkerClusterGroup from 'react-leaflet-cluster'
import L from 'leaflet'
import { Layers, Maximize2 } from 'lucide-react'
import 'react-leaflet-cluster/dist/assets/MarkerCluster.css'
import { BANDS, BAND_BY_ID } from '../lib/priority'
import { formatTimestamp } from '../lib/format'

const GUJARAT_CENTER = [22.4, 71.8]

const BASEMAPS = {
  light: {
    label: 'Light',
    url: 'https://server.arcgisonline.com/ArcGIS/rest/services/Canvas/World_Light_Gray_Base/MapServer/tile/{z}/{y}/{x}',
    attribution: 'Tiles &copy; Esri, HERE, Garmin, &copy; OpenStreetMap contributors',
    maxZoom: 16,
  },
  streets: {
    label: 'Streets',
    url: 'https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png',
    attribution: '&copy; OpenStreetMap contributors',
  },
  satellite: {
    label: 'Satellite',
    url: 'https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}',
    attribution: 'Imagery &copy; Esri, Maxar, Earthstar Geographics',
  },
}

const BAND_RANK = Object.fromEntries(BANDS.map((band, i) => [band.id, i])) // 0 = Critical
const MARKER_SIZE = { Critical: 18, High: 15, Watch: 12, Routine: 11 }

const iconCache = new Map()
function markerIcon(bandId, selected) {
  const key = `${bandId}-${selected}`
  if (!iconCache.has(key)) {
    const band = BAND_BY_ID[bandId] || BAND_BY_ID.Routine
    const size = MARKER_SIZE[band.id] + (selected ? 6 : 0)
    iconCache.set(
      key,
      L.divIcon({
        className: 'fire-marker-wrap',
        html: `<span class="fire-marker ${selected ? 'is-selected' : ''} ${band.id === 'Critical' ? 'is-critical' : ''}" style="--c:${band.color};width:${size}px;height:${size}px"></span>`,
        iconSize: [size, size],
        iconAnchor: [size / 2, size / 2],
      }),
    )
  }
  return iconCache.get(key)
}

// Cluster bubble takes the colour of the most severe detection inside it.
function clusterIcon(cluster) {
  const children = cluster.getAllChildMarkers()
  const worst = Math.min(...children.map((m) => m.options.bandRank ?? BANDS.length - 1))
  const band = BANDS[worst]
  const count = cluster.getChildCount()
  const size = count < 10 ? 32 : count < 50 ? 38 : 44
  return L.divIcon({
    className: 'fire-cluster-wrap',
    html: `<span class="fire-cluster" style="--c:${band.color};width:${size}px;height:${size}px" title="${count} detections, most severe: ${band.id}">${count}</span>`,
    iconSize: [size, size],
  })
}

function FlyTo({ target }) {
  const map = useMap()
  const lat = target?.latitude
  const lng = target?.longitude
  useEffect(() => {
    if (lat === undefined || lng === undefined) return
    map.flyTo([lat, lng], Math.max(map.getZoom(), 11), { duration: 0.8 })
  }, [map, lat, lng])
  return null
}

function FitButton({ map, detections }) {
  const fit = () => {
    if (!map || !detections.length) return
    const bounds = L.latLngBounds(detections.map((d) => [d.latitude, d.longitude]))
    map.fitBounds(bounds.pad(0.1), { maxZoom: 11 })
  }
  return (
    <button type="button" className="map-btn" onClick={fit} title="Fit to results" aria-label="Fit map to results">
      <Maximize2 size={15} />
    </button>
  )
}

export default function DetectionMap({ detections, selectedId, onSelect, cluster = true, height = '100%' }) {
  const [basemap, setBasemap] = useState('light')
  const [layersOpen, setLayersOpen] = useState(false)
  const [map, setMap] = useState(null)
  const tiles = BASEMAPS[basemap]

  // Draw severe detections last so they sit on top.
  const ordered = useMemo(
    () => [...detections].sort((a, b) => (a.alert_priority ?? 0) - (b.alert_priority ?? 0)),
    [detections],
  )
  const selected = selectedId ? detections.find((d) => d.id === selectedId) : null

  const markers = ordered.map((d) => (
    <Marker
      key={d.id}
      position={[d.latitude, d.longitude]}
      icon={markerIcon(d.priority_band, d.id === selectedId)}
      bandRank={BAND_RANK[d.priority_band] ?? BANDS.length - 1}
      zIndexOffset={d.id === selectedId ? 2000 : (BANDS.length - (BAND_RANK[d.priority_band] ?? 3)) * 100}
      eventHandlers={{ click: () => onSelect?.(d.id) }}
      keyboard
      title={`${d.priority_band} priority detection`}
    >
      <Tooltip direction="top" offset={[0, -8]}>
        <strong>{d.priority_band}</strong> · priority {Math.round(d.alert_priority ?? 0)}
        <br />
        {formatTimestamp(d.detected_at)} · {Number(d.frp ?? 0).toFixed(1)} MW
      </Tooltip>
    </Marker>
  ))

  return (
    <div className="map-shell" style={{ height }}>
      <MapContainer ref={setMap} center={GUJARAT_CENTER} zoom={7} zoomControl className="map" scrollWheelZoom>
        <TileLayer key={basemap} url={tiles.url} attribution={tiles.attribution} maxNativeZoom={tiles.maxZoom ?? 19} />
        {cluster ? (
          <MarkerClusterGroup
            chunkedLoading
            showCoverageOnHover={false}
            maxClusterRadius={40}
            iconCreateFunction={clusterIcon}
          >
            {markers}
          </MarkerClusterGroup>
        ) : (
          markers
        )}
        <FlyTo target={selected} />
      </MapContainer>

      <div className="map-controls">
        <FitButton map={map} detections={detections} />
        <button
          type="button"
          className="map-btn"
          aria-expanded={layersOpen}
          aria-label="Choose basemap"
          title="Basemap"
          onClick={() => setLayersOpen((v) => !v)}
        >
          <Layers size={15} />
        </button>
        {layersOpen && (
          <div className="map-menu" role="menu">
            {Object.entries(BASEMAPS).map(([id, b]) => (
              <button
                key={id}
                type="button"
                role="menuitemradio"
                aria-checked={basemap === id}
                className={basemap === id ? 'is-active' : ''}
                onClick={() => {
                  setBasemap(id)
                  setLayersOpen(false)
                }}
              >
                {b.label}
              </button>
            ))}
          </div>
        )}
      </div>

      <ul className="map-legend" aria-label="Map legend">
        {BANDS.map((band) => (
          <li key={band.id}>
            <span className="legend-dot" style={{ background: band.color }} aria-hidden="true" />
            {band.id}
          </li>
        ))}
      </ul>
    </div>
  )
}
