import { BANDS } from './priority'

export const ALL_BANDS = () => new Set(BANDS.map((b) => b.id))

export function countByBand(detections) {
  const counts = Object.fromEntries(BANDS.map((b) => [b.id, 0]))
  for (const d of detections) counts[d.priority_band] = (counts[d.priority_band] || 0) + 1
  return counts
}
