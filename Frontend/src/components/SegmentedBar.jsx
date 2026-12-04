import { BANDS } from '../lib/priority'
import { formatNumber } from '../lib/format'

/** Tall segmented bar: share of detections per priority band, with a legend. */
export default function SegmentedBar({ counts }) {
  const total = BANDS.reduce((sum, band) => sum + (counts?.[band.id] || 0), 0)
  if (!total) return null

  return (
    <div className="segmented">
      <div
        className="segmented-bar"
        role="img"
        aria-label={BANDS.map((b) => `${b.id}: ${counts[b.id] || 0}`).join(', ')}
      >
        {BANDS.map((band) => {
          const value = counts[band.id] || 0
          if (!value) return null
          const share = value / total
          return (
            <div
              key={band.id}
              className="segmented-part"
              style={{ flexGrow: value, background: band.color }}
              title={`${band.id}: ${formatNumber(value)} (${Math.round(share * 100)}%)`}
            >
              {share >= 0.08 && (
                <span className={band.id === 'Routine' ? 'ink-dark' : 'ink-light'}>{Math.round(share * 100)}%</span>
              )}
            </div>
          )
        })}
      </div>
      <ul className="legend">
        {BANDS.map((band) => (
          <li key={band.id}>
            <span className="legend-swatch" style={{ background: band.color }} aria-hidden="true" />
            {band.id}
            <strong>{formatNumber(counts[band.id] || 0)}</strong>
          </li>
        ))}
      </ul>
    </div>
  )
}
