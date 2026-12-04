const EXPORT_COLUMNS = [
  'id',
  'detected_at',
  'latitude',
  'longitude',
  'frp',
  'bright_ti4',
  'bright_ti5',
  'priority_band',
  'alert_priority',
  'probability_industrial',
  'prediction',
  'active_days_30d',
  'recent_active_days_7d',
  'nearest_industrial_km',
  'nearest_power_plant_km',
  'nearest_storage_tank_km',
  'nearest_chimney_km',
  'storage_tank_count_2km',
]

function download(filename, content, type) {
  const url = URL.createObjectURL(new Blob([content], { type }))
  const link = document.createElement('a')
  link.href = url
  link.download = filename
  link.click()
  setTimeout(() => URL.revokeObjectURL(url), 1000)
}

const csvCell = (value) => {
  if (value === null || value === undefined) return ''
  const text = String(value)
  return /[",\n]/.test(text) ? `"${text.replace(/"/g, '""')}"` : text
}

export function exportCsv(detections, filename = 'detections.csv') {
  const rows = [EXPORT_COLUMNS.join(','), ...detections.map((d) => EXPORT_COLUMNS.map((c) => csvCell(d[c])).join(','))]
  download(filename, rows.join('\n'), 'text/csv;charset=utf-8')
}

export function exportGeoJson(detections, filename = 'detections.geojson') {
  const collection = {
    type: 'FeatureCollection',
    features: detections.map((d) => ({
      type: 'Feature',
      geometry: { type: 'Point', coordinates: [d.longitude, d.latitude] },
      properties: Object.fromEntries(EXPORT_COLUMNS.filter((c) => c !== 'latitude' && c !== 'longitude').map((c) => [c, d[c]])),
    })),
  }
  download(filename, JSON.stringify(collection), 'application/geo+json')
}
