// Convert API detections into the shape the UI renders.

export const RISK_TYPE = {
  High: 'red',
  Moderate: 'orange',
  Low: 'yellow',
}

export const typePalette = {
  red: '#ef4444',
  purple: '#8b5cf6',
  orange: '#f97316',
  yellow: '#facc15',
}

const isNum = (value) => value !== null && value !== undefined && Number.isFinite(Number(value))

export const formatKm = (value) => (isNum(value) ? `${Number(value).toFixed(2)} km` : 'Not found nearby')

export const formatNumber = (value, digits = 2) => (isNum(value) ? Number(value).toFixed(digits) : '—')

export const formatCoordinates = (lat, lng) => `${Number(lat).toFixed(4)}°N, ${Number(lng).toFixed(4)}°E`

export function formatTimestamp(iso) {
  if (!iso) return 'Unknown'
  // "2026-09-25T20:36:00Z" -> "2026-09-25 20:36 UTC"
  const match = /^(\d{4}-\d{2}-\d{2})(?:T(\d{2}:\d{2}))?/.exec(iso)
  if (!match) return iso
  return match[2] ? `${match[1]} ${match[2]} UTC` : match[1]
}

export function formatRelative(date) {
  if (!date) return 'never'
  const seconds = Math.max(0, Math.round((Date.now() - new Date(date).getTime()) / 1000))
  if (seconds < 60) return 'just now'
  const minutes = Math.round(seconds / 60)
  if (minutes < 60) return `${minutes} min ago`
  const hours = Math.round(minutes / 60)
  if (hours < 48) return `${hours} h ago`
  return `${Math.round(hours / 24)} days ago`
}

function sensorLabel(detection) {
  const parts = [detection.instrument || 'VIIRS', detection.satellite].filter(Boolean)
  return `NASA FIRMS / ${parts.join(' ')}`
}

export function toIncident(detection, index) {
  const risk = detection.risk_level || 'Low'
  const probability = Number(detection.probability_industrial || 0)
  const isIndustrial = Number(detection.prediction) === 1
  const frp = Number(detection.frp ?? detection.current_frp ?? 0)
  const activeDays = Number(detection.active_days_30d || 0)
  const recentActiveDays = Number(detection.recent_active_days_7d || 0)
  const lat = Number(detection.latitude)
  const lng = Number(detection.longitude)
  const detectedAt = detection.detected_at || detection.acq_date

  const classification = isIndustrial ? 'Industrial / Persistent Thermal Source' : 'Other Thermal Detection'
  const osmAvailable = detection.osm_data_available !== 0

  const infrastructure = !osmAvailable
    ? 'Infrastructure data unavailable'
    : isNum(detection.nearest_industrial_km)
      ? `${formatKm(detection.nearest_industrial_km)} from nearest industrial feature`
      : 'No mapped industrial feature nearby'

  return {
    id: detection.id || `FIRMS-${String(index + 1).padStart(4, '0')}`,
    title: classification,
    classification,
    isIndustrial,
    category: isIndustrial ? 'Industrial' : 'Other',
    riskScore: risk,
    type: RISK_TYPE[risk] || 'yellow',
    lat,
    lng,
    coordinates: formatCoordinates(lat, lng),
    infrastructure,
    probability,
    confidence: `${(probability * 100).toFixed(1)}%`,
    frp,
    activeDays,
    recentActiveDays,
    detectedAt,
    timestamp: formatTimestamp(detectedAt),
    sensor: sensorLabel(detection),
    summary:
      `Detected with ${frp.toFixed(2)} MW fire radiative power. ` +
      `This location was active on ${activeDays} of the last 30 days (${recentActiveDays} of the last 7). ` +
      `The Random Forest model gives a ${(probability * 100).toFixed(1)}% probability that this is an industrial / persistent source.`,
    raw: detection,
  }
}

// Group industrial detections that are close together into "sites".
const SITE_GRID_DEG = 0.02 // ~2 km

export function groupIndustrialSites(incidents) {
  const groups = new Map()

  for (const incident of incidents) {
    if (!incident.isIndustrial) continue
    const key = `${Math.round(incident.lat / SITE_GRID_DEG)}_${Math.round(incident.lng / SITE_GRID_DEG)}`
    if (!groups.has(key)) groups.set(key, [])
    groups.get(key).push(incident)
  }

  return [...groups.values()]
    .map((items) => {
      const frps = items.map((i) => i.frp)
      const distances = items
        .map((i) => i.raw.nearest_industrial_km)
        .filter(isNum)
        .map(Number)
      const lat = items.reduce((sum, i) => sum + i.lat, 0) / items.length
      const lng = items.reduce((sum, i) => sum + i.lng, 0) / items.length
      const latest = items.reduce((a, b) => ((a.detectedAt || '') > (b.detectedAt || '') ? a : b))

      return {
        id: latest.id,
        lat,
        lng,
        coordinates: formatCoordinates(lat, lng),
        detections: items.length,
        maxActiveDays: Math.max(...items.map((i) => i.activeDays)),
        meanFrp: frps.reduce((a, b) => a + b, 0) / frps.length,
        maxFrp: Math.max(...frps),
        meanProbability: items.reduce((sum, i) => sum + i.probability, 0) / items.length,
        nearestIndustrialKm: distances.length ? Math.min(...distances) : null,
        storageTanks: Math.max(...items.map((i) => Number(i.raw.storage_tank_count_2km || 0))),
        lastSeen: latest.timestamp,
      }
    })
    .sort((a, b) => b.detections - a.detections)
}
