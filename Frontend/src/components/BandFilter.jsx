import { BANDS } from '../lib/priority'

/** Toggle chips for priority bands. `selected` is a Set of band ids. */
export default function BandFilter({ selected, onChange, counts }) {
  const toggle = (id) => {
    const next = new Set(selected)
    if (next.has(id)) next.delete(id)
    else next.add(id)
    onChange(next)
  }

  return (
    <div className="chips" role="group" aria-label="Filter by priority band">
      {BANDS.map((band) => {
        const active = selected.has(band.id)
        const Icon = band.icon
        return (
          <button
            key={band.id}
            type="button"
            className={`chip ${active ? 'is-active' : ''}`}
            aria-pressed={active}
            onClick={() => toggle(band.id)}
          >
            <span className="legend-dot" style={{ background: band.color }} aria-hidden="true" />
            <Icon size={13} aria-hidden="true" />
            {band.id}
            {counts && <span className="chip-count">{counts[band.id] || 0}</span>}
          </button>
        )
      })}
    </div>
  )
}
