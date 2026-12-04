import { useMemo } from 'react'
import { formatKm, groupIndustrialSites } from '../lib/detections'
import StateMessage from './StateMessage'

export default function RoutineView({ incidents }) {
  const sites = useMemo(() => groupIndustrialSites(incidents), [incidents])
  const totalDetections = sites.reduce((sum, s) => sum + s.detections, 0)
  const distances = sites.map((s) => s.nearestIndustrialKm).filter((d) => d !== null)
  const averageDistance = distances.length ? distances.reduce((a, b) => a + b, 0) / distances.length : null

  return (
    <section className="routine-shell">
      <div className="routine-header">
        <div>
          <p className="panel-kicker">Persistent Source Classification</p>
          <h2>Industrial / Persistent Sources</h2>
        </div>
        <div className="routine-summary">
          <div className="metric-pill">
            <span className="metric-label">Sites (~2 km clusters)</span>
            <strong>{sites.length}</strong>
          </div>
        </div>
      </div>

      <div className="routine-stats">
        <div className="stat-block">
          <span className="stat-label">Detections classified industrial</span>
          <strong>{totalDetections}</strong>
        </div>
        <div className="stat-block">
          <span className="stat-label">Avg. distance to industrial area</span>
          <strong>{averageDistance === null ? '—' : `${averageDistance.toFixed(2)} km`}</strong>
        </div>
        <div className="stat-block">
          <span className="stat-label">Most persistent site</span>
          <strong>{sites.length ? `${Math.max(...sites.map((s) => s.maxActiveDays))} / 30 days` : '—'}</strong>
        </div>
      </div>

      {sites.length === 0 ? (
        <StateMessage
          kind="empty"
          title="No industrial sources detected"
          message="No detections in the current data were classified as industrial / persistent."
        />
      ) : (
        <div className="routine-grid">
          {sites.map((site) => (
            <article key={site.id} className="routine-card">
              <div className="routine-card-header">
                <span className="routine-type-pill">
                  {(site.meanProbability * 100).toFixed(0)}% industrial probability
                </span>
                <span className="routine-status-dot" />
              </div>

              <h3>{site.coordinates}</h3>
              <p className="routine-subtext">
                {site.detections} detection{site.detections === 1 ? '' : 's'} • last seen {site.lastSeen}
              </p>

              <dl className="routine-metrics">
                <div>
                  <dt>Active days (30 d)</dt>
                  <dd>{site.maxActiveDays} / 30</dd>
                </div>
                <div>
                  <dt>Industrial proximity</dt>
                  <dd>{formatKm(site.nearestIndustrialKm)}</dd>
                </div>
                <div>
                  <dt>Mean / max FRP</dt>
                  <dd>
                    {site.meanFrp.toFixed(1)} / {site.maxFrp.toFixed(1)} MW
                  </dd>
                </div>
                <div>
                  <dt>Storage tanks (2 km)</dt>
                  <dd>{site.storageTanks}</dd>
                </div>
              </dl>
            </article>
          ))}
        </div>
      )}
    </section>
  )
}
