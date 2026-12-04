const isNum = (value) => value !== null && value !== undefined && value !== '' && Number.isFinite(Number(value))

export const formatNumber = (value, digits = 0) =>
  isNum(value)
    ? Number(value).toLocaleString('en-IN', { minimumFractionDigits: digits, maximumFractionDigits: digits })
    : '—'

export const formatKm = (value) => (isNum(value) ? `${Number(value).toFixed(2)} km` : '—')

export const formatPercent = (value, digits = 0) => (isNum(value) ? `${(Number(value) * 100).toFixed(digits)}%` : '—')

export const formatCoordinates = (lat, lng) => `${Number(lat).toFixed(4)}°N, ${Number(lng).toFixed(4)}°E`

/** "2026-09-25T20:36:00Z" -> "25 Sep 2026, 20:36 UTC" */
export function formatTimestamp(iso) {
  if (!iso) return 'Unknown'
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return iso
  const day = date.toLocaleDateString('en-GB', { day: '2-digit', month: 'short', year: 'numeric', timeZone: 'UTC' })
  if (!iso.includes('T')) return day
  const time = date.toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit', timeZone: 'UTC' })
  return `${day}, ${time} UTC`
}

/** "2026-09-25" -> "25 Sep" */
export function formatShortDate(isoDate) {
  const date = new Date(`${isoDate}T00:00:00Z`)
  if (Number.isNaN(date.getTime())) return isoDate
  return date.toLocaleDateString('en-GB', { day: 'numeric', month: 'short', timeZone: 'UTC' })
}

export function formatRelative(value) {
  if (!value) return 'never'
  const seconds = Math.max(0, Math.round((Date.now() - new Date(value).getTime()) / 1000))
  if (seconds < 60) return 'just now'
  const minutes = Math.round(seconds / 60)
  if (minutes < 60) return `${minutes} min ago`
  const hours = Math.round(minutes / 60)
  if (hours < 48) return `${hours} h ago`
  return `${Math.round(hours / 24)} days ago`
}

export { isNum }
