import { useMemo, useState } from 'react'
import { ChevronRight, Search } from 'lucide-react'
import { useData } from '../data/context'
import { countByBand } from '../lib/bands'
import { bandOf } from '../lib/priority'
import { formatCoordinates, formatKm, formatNumber, formatTimestamp } from '../lib/format'
import { useDrawer } from '../lib/useDrawer'
import BandFilter from '../components/BandFilter'
import PriorityBadge from '../components/PriorityBadge'
import StateMessage from '../components/StateMessage'

const PAGE = 50

function nearestHazard(d) {
  const options = [
    ['storage tank', d.nearest_storage_tank_km],
    ['power plant', d.nearest_power_plant_km],
    ['chimney', d.nearest_chimney_km],
  ].filter(([, km]) => km !== null && km !== undefined)
  if (!options.length) return 'No hazardous infrastructure mapped nearby'
  const [name, km] = options.reduce((a, b) => (a[1] <= b[1] ? a : b))
  return `${formatKm(km)} to nearest ${name}`
}

export default function Alerts() {
  const { detections } = useData()
  const { open } = useDrawer()
  const [bands, setBands] = useState(() => new Set(['Critical', 'High']))
  const [query, setQuery] = useState('')
  const [limit, setLimit] = useState(PAGE)

  const counts = useMemo(() => countByBand(detections), [detections])

  const queue = useMemo(() => {
    const q = query.trim().toLowerCase()
    return detections
      .filter((d) => bands.has(d.priority_band))
      .filter(
        (d) =>
          !q ||
          d.id.toLowerCase().includes(q) ||
          (d.acq_date || '').includes(q) ||
          formatCoordinates(d.latitude, d.longitude).toLowerCase().includes(q),
      )
      .sort((a, b) => (b.alert_priority ?? 0) - (a.alert_priority ?? 0))
  }, [detections, bands, query])

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1>Alert queue</h1>
          <p className="muted">Highest alert priority first. Select an alert to see why it scored that way.</p>
        </div>
      </header>

      <div className="toolbar">
        <BandFilter
          selected={bands}
          counts={counts}
          onChange={(next) => {
            setBands(next)
            setLimit(PAGE)
          }}
        />
        <label className="search">
          <Search size={15} aria-hidden="true" />
          <input
            type="search"
            placeholder="Search ID, date or coordinates"
            value={query}
            onChange={(e) => {
              setQuery(e.target.value)
              setLimit(PAGE)
            }}
            aria-label="Search alerts"
          />
        </label>
      </div>

      {queue.length === 0 ? (
        <StateMessage kind="empty" title="No alerts match" message="Try including more priority bands." />
      ) : (
        <div className="card card-flush">
          <ul className="queue">
            {queue.slice(0, limit).map((d, i) => {
              const band = bandOf(d)
              return (
                <li key={d.id}>
                  <button type="button" className="queue-row" onClick={() => open(d.id)}>
                    <span className="queue-rank">{i + 1}</span>
                    <span className="queue-score">
                      <span className="queue-score-value">{Math.round(d.alert_priority ?? 0)}</span>
                      <span className="meter meter-sm" aria-hidden="true">
                        <span
                          className="meter-fill"
                          style={{ width: `${d.alert_priority ?? 0}%`, background: band.color }}
                        />
                      </span>
                    </span>
                    <span className="queue-main">
                      <span className="queue-line">
                        <PriorityBadge band={d.priority_band} size="sm" />
                        <strong>{formatCoordinates(d.latitude, d.longitude)}</strong>
                      </span>
                      <span className="muted">
                        {formatTimestamp(d.detected_at)} · {formatNumber(d.frp, 1)} MW · {nearestHazard(d)}
                      </span>
                    </span>
                    <span className="queue-meta muted">
                      {d.active_days_30d === 1 ? 'First detection here' : `${d.active_days_30d} active days / 30`}
                    </span>
                    <ChevronRight size={16} className="muted" aria-hidden="true" />
                  </button>
                </li>
              )
            })}
          </ul>
          {limit < queue.length && (
            <div className="list-foot">
              <button type="button" className="btn btn-secondary" onClick={() => setLimit((n) => n + PAGE)}>
                Show more ({queue.length - limit} remaining)
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
