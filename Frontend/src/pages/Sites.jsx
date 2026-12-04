import { useMemo } from 'react'
import { ChevronRight } from 'lucide-react'
import { useData } from '../data/context'
import { formatCoordinates, formatKm, formatNumber, formatPercent, formatTimestamp } from '../lib/format'
import { useDrawer } from '../lib/useDrawer'
import StateMessage from '../components/StateMessage'
import StatTile from '../components/StatTile'

export default function Sites() {
  const { sites } = useData()
  const { open } = useDrawer()

  const stats = useMemo(() => {
    const detections = sites.reduce((sum, s) => sum + s.detections, 0)
    const distances = sites.map((s) => s.nearest_industrial_km).filter((d) => d !== null && d !== undefined)
    return {
      detections,
      avgDistance: distances.length ? distances.reduce((a, b) => a + b, 0) / distances.length : null,
      maxActive: sites.length ? Math.max(...sites.map((s) => s.active_days_30d)) : 0,
    }
  }, [sites])

  const maxDetections = Math.max(1, ...sites.map((s) => s.detections))

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1>Industrial sites</h1>
          <p className="muted">
            Detections classified as industrial or persistent, grouped into ~2 km sites. These are mostly routine flares
            and process heat, filtered out of the alert queue unless something changes.
          </p>
        </div>
      </header>

      <section className="stat-grid stat-grid-3">
        <StatTile label="Sites" value={formatNumber(sites.length)} />
        <StatTile label="Detections at these sites" value={formatNumber(stats.detections)} />
        <StatTile
          label="Most persistent site"
          value={`${stats.maxActive} / 30 days`}
          hint={stats.avgDistance !== null ? `Average ${formatKm(stats.avgDistance)} to industrial land use` : null}
        />
      </section>

      {sites.length === 0 ? (
        <StateMessage kind="empty" title="No industrial sites" message="No detections were classified as industrial." />
      ) : (
        <div className="card card-flush table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Site</th>
                <th>Detections</th>
                <th className="num">Active days / 30</th>
                <th className="num">Mean / max FRP</th>
                <th className="num">Industrial probability</th>
                <th className="num">Industrial area</th>
                <th>Last seen</th>
                <th aria-label="Open" />
              </tr>
            </thead>
            <tbody>
              {sites.map((site) => (
                <tr
                  key={site.id}
                  className="row-link"
                  tabIndex={0}
                  onClick={() => open(site.latest_detection_id)}
                  onKeyDown={(e) => (e.key === 'Enter' || e.key === ' ') && open(site.latest_detection_id)}
                >
                  <td>
                    <strong>{formatCoordinates(site.latitude, site.longitude)}</strong>
                    <div className="muted small">{site.id}</div>
                  </td>
                  <td>
                    <div className="inline-bar">
                      <span className="inline-bar-fill" style={{ width: `${(site.detections / maxDetections) * 100}%` }} />
                      <span className="num">{site.detections}</span>
                    </div>
                  </td>
                  <td className="num">{site.active_days_30d}</td>
                  <td className="num">
                    {formatNumber(site.mean_frp, 1)} / {formatNumber(site.max_frp, 1)} MW
                  </td>
                  <td className="num">{formatPercent(site.mean_probability_industrial)}</td>
                  <td className="num">{formatKm(site.nearest_industrial_km)}</td>
                  <td className="nowrap">{formatTimestamp(site.last_seen)}</td>
                  <td>
                    <ChevronRight size={16} className="muted" aria-hidden="true" />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
