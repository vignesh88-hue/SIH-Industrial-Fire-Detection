import { useMemo, useState } from 'react'
import { Download, Search } from 'lucide-react'
import { useData } from '../data/context'
import { ALL_BANDS, countByBand } from '../lib/bands'
import { exportCsv, exportGeoJson } from '../lib/exporters'
import { formatCoordinates, formatNumber, formatPercent, formatTimestamp } from '../lib/format'
import { useDrawer } from '../lib/useDrawer'
import BandFilter from '../components/BandFilter'
import PriorityBadge from '../components/PriorityBadge'
import StateMessage from '../components/StateMessage'

const PAGE = 100
const SORTS = {
  time: { label: 'Newest first', fn: (a, b) => (b.detected_at || '').localeCompare(a.detected_at || '') },
  priority: { label: 'Highest priority', fn: (a, b) => (b.alert_priority ?? 0) - (a.alert_priority ?? 0) },
  frp: { label: 'Highest FRP', fn: (a, b) => (b.frp ?? 0) - (a.frp ?? 0) },
}

export default function Archive() {
  const { detections } = useData()
  const { open } = useDrawer()
  const [bands, setBands] = useState(ALL_BANDS)
  const [source, setSource] = useState('all')
  const [query, setQuery] = useState('')
  const [sort, setSort] = useState('time')
  const [limit, setLimit] = useState(PAGE)

  const counts = useMemo(() => countByBand(detections), [detections])

  const rows = useMemo(() => {
    const q = query.trim().toLowerCase()
    return detections
      .filter((d) => bands.has(d.priority_band))
      .filter((d) => source === 'all' || (source === 'industrial') === (d.prediction === 1))
      .filter(
        (d) =>
          !q ||
          d.id.toLowerCase().includes(q) ||
          (d.acq_date || '').includes(q) ||
          formatCoordinates(d.latitude, d.longitude).toLowerCase().includes(q),
      )
      .sort(SORTS[sort].fn)
  }, [detections, bands, source, query, sort])

  const resetPaging = (fn) => (value) => {
    fn(value)
    setLimit(PAGE)
  }

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1>Archive</h1>
          <p className="muted">
            All {formatNumber(detections.length)} detections in the current window with their features and scores.
          </p>
        </div>
        <div className="head-actions">
          <button type="button" className="btn btn-secondary" onClick={() => exportCsv(rows)} disabled={!rows.length}>
            <Download size={15} aria-hidden="true" /> CSV
          </button>
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => exportGeoJson(rows)}
            disabled={!rows.length}
          >
            <Download size={15} aria-hidden="true" /> GeoJSON
          </button>
        </div>
      </header>

      <div className="toolbar">
        <BandFilter selected={bands} onChange={resetPaging(setBands)} counts={counts} />
        <div className="toolbar-right">
          <label className="select">
            <span>Source</span>
            <select value={source} onChange={(e) => resetPaging(setSource)(e.target.value)}>
              <option value="all">All</option>
              <option value="industrial">Industrial</option>
              <option value="other">Other</option>
            </select>
          </label>
          <label className="select">
            <span>Sort</span>
            <select value={sort} onChange={(e) => setSort(e.target.value)}>
              {Object.entries(SORTS).map(([id, s]) => (
                <option key={id} value={id}>
                  {s.label}
                </option>
              ))}
            </select>
          </label>
          <label className="search">
            <Search size={15} aria-hidden="true" />
            <input
              type="search"
              placeholder="Search ID, date or coordinates"
              value={query}
              onChange={(e) => resetPaging(setQuery)(e.target.value)}
              aria-label="Search detections"
            />
          </label>
        </div>
      </div>

      <p className="muted small">{formatNumber(rows.length)} matching detections · exports include all matches</p>

      {rows.length === 0 ? (
        <StateMessage kind="empty" title="No matching detections" message="Try a different search or filter." />
      ) : (
        <div className="card card-flush table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Priority</th>
                <th>Detected</th>
                <th>Location</th>
                <th className="num">FRP (MW)</th>
                <th className="num">Industrial prob.</th>
                <th className="num">Active days / 30</th>
                <th>ID</th>
              </tr>
            </thead>
            <tbody>
              {rows.slice(0, limit).map((d) => (
                <tr
                  key={d.id}
                  className="row-link"
                  tabIndex={0}
                  onClick={() => open(d.id)}
                  onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && open(d.id)}
                >
                  <td>
                    <PriorityBadge band={d.priority_band} score={d.alert_priority} size="sm" />
                  </td>
                  <td className="nowrap">{formatTimestamp(d.detected_at)}</td>
                  <td className="nowrap">{formatCoordinates(d.latitude, d.longitude)}</td>
                  <td className="num">{formatNumber(d.frp, 2)}</td>
                  <td className="num">{formatPercent(d.probability_industrial)}</td>
                  <td className="num">{d.active_days_30d ?? '—'}</td>
                  <td className="muted mono small">{d.id}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {limit < rows.length && (
            <div className="list-foot">
              <button type="button" className="btn btn-secondary" onClick={() => setLimit((n) => n + PAGE)}>
                Show more ({rows.length - limit} remaining)
              </button>
            </div>
          )}
        </div>
      )}
    </div>
  )
}
