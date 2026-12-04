import { useMemo } from 'react'
import { Link } from 'react-router-dom'
import { ArrowRight, Factory, Flame, MapPin } from 'lucide-react'
import { useData } from '../data/context'
import { BAND_BY_ID } from '../lib/priority'
import { formatCoordinates, formatNumber, formatTimestamp } from '../lib/format'
import { useDrawer } from '../lib/useDrawer'
import DailyChart from '../components/DailyChart'
import PriorityBadge from '../components/PriorityBadge'
import SegmentedBar from '../components/SegmentedBar'
import StatTile from '../components/StatTile'

const TOP_ALERTS = 6

export default function Overview() {
  const { detections, summary, daily, sites } = useData()
  const { open } = useDrawer()

  const topAlerts = useMemo(
    () =>
      [...detections]
        .filter((d) => d.priority_band === 'Critical' || d.priority_band === 'High')
        .sort((a, b) => (b.alert_priority ?? 0) - (a.alert_priority ?? 0))
        .slice(0, TOP_ALERTS),
    [detections],
  )

  const counts = summary?.priority || {}
  const suppressed = counts.Routine || 0

  return (
    <div className="page">
      <header className="page-head">
        <div>
          <h1>Overview</h1>
          <p className="muted">
            Satellite fire detections ranked by alert priority. Routine industrial flares are separated out so new and
            hazardous fires stand out.
          </p>
        </div>
      </header>

      <section className="hero-card card">
        <div className="hero-main">
          <div className="eyebrow">Needs attention</div>
          <div className="hero-figure">{formatNumber((counts.Critical || 0) + (counts.High || 0))}</div>
          <div className="muted">
            Critical and high-priority detections out of {formatNumber(summary?.total ?? detections.length)}
          </div>
        </div>
        <div className="hero-side">
          <SegmentedBar counts={counts} />
        </div>
      </section>

      <section className="stat-grid">
        <StatTile
          label="Critical"
          value={formatNumber(counts.Critical || 0)}
          accent={BAND_BY_ID.Critical.color}
          hint="Verify immediately"
        />
        <StatTile
          label="High"
          value={formatNumber(counts.High || 0)}
          accent={BAND_BY_ID.High.color}
          hint="Review soon"
        />
        <StatTile
          label="Routine sources filtered"
          icon={Factory}
          value={formatNumber(suppressed)}
          hint="Recognised persistent industrial flares"
        />
        <StatTile
          label="Industrial sites"
          icon={MapPin}
          value={formatNumber(sites.length)}
          hint="Clusters of persistent sources (~2 km)"
        />
        <StatTile
          label="Peak fire power"
          icon={Flame}
          value={`${formatNumber(summary?.max_frp, 1)} MW`}
          hint={`Average ${formatNumber(summary?.avg_frp, 1)} MW`}
        />
      </section>

      <div className="grid-2">
        <section className="card">
          <div className="card-head">
            <div>
              <h2>Detections per day</h2>
              <p className="muted">Stacked by alert priority band</p>
            </div>
          </div>
          {daily.length ? <DailyChart days={daily} /> : <p className="muted">No daily statistics available.</p>}
        </section>

        <section className="card">
          <div className="card-head">
            <div>
              <h2>Top alerts</h2>
              <p className="muted">Highest alert priority first</p>
            </div>
            <Link to="/alerts" className="btn btn-ghost btn-sm">
              Alert queue <ArrowRight size={14} aria-hidden="true" />
            </Link>
          </div>
          {topAlerts.length === 0 ? (
            <p className="muted">No critical or high-priority detections in this window.</p>
          ) : (
            <ul className="alert-list">
              {topAlerts.map((d) => (
                <li key={d.id}>
                  <button type="button" className="alert-row" onClick={() => open(d.id)}>
                    <PriorityBadge band={d.priority_band} score={d.alert_priority} size="sm" />
                    <span className="alert-main">
                      <strong>{formatCoordinates(d.latitude, d.longitude)}</strong>
                      <span className="muted">
                        {formatTimestamp(d.detected_at)} · {formatNumber(d.frp, 1)} MW
                      </span>
                    </span>
                    <ArrowRight size={15} className="muted" aria-hidden="true" />
                  </button>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>
    </div>
  )
}
