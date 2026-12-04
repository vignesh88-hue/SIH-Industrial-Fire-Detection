import { BAND_BY_ID } from '../lib/priority'

/** Band name + icon + colour swatch (never colour alone). */
export default function PriorityBadge({ band, score, size = 'md' }) {
  const meta = BAND_BY_ID[band] || BAND_BY_ID.Routine
  const Icon = meta.icon

  return (
    <span className={`badge badge-${size} band-${meta.id.toLowerCase()}`} title={meta.description}>
      <Icon size={size === 'sm' ? 12 : 14} aria-hidden="true" />
      {meta.id}
      {typeof score === 'number' && <span className="badge-score">{Math.round(score)}</span>}
    </span>
  )
}
