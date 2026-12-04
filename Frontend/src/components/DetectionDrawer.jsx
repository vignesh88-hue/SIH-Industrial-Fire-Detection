import { useEffect, useRef, useState } from 'react'
import { Check, Copy, ExternalLink, X } from 'lucide-react'
import { useData } from '../data/context'
import { bandOf } from '../lib/priority'
import { formatCoordinates, formatKm, formatNumber, formatPercent, formatTimestamp } from '../lib/format'
import { useDrawer } from '../lib/useDrawer'
import FactorBars from './FactorBars'
import PriorityBadge from './PriorityBadge'

function Field({ label, children }) {
  return (
    <div className="field">
      <dt>{label}</dt>
      <dd>{children}</dd>
    </div>
  )
}

function CopyButton({ text }) {
  const [copied, setCopied] = useState(false)
  return (
    <button
      type="button"
      className="btn btn-ghost btn-sm"
      onClick={() =>
        navigator.clipboard?.writeText(text).then(() => {
          setCopied(true)
          setTimeout(() => setCopied(false), 1500)
        })
      }
    >
      {copied ? <Check size={14} aria-hidden="true" /> : <Copy size={14} aria-hidden="true" />}
      {copied ? 'Copied' : 'Copy coordinates'}
    </button>
  )
}

export default function DetectionDrawer() {
  const { openId, close } = useDrawer()
  const { byId, status } = useData()
  const panelRef = useRef(null)
  const detection = openId ? byId.get(openId) : null

  useEffect(() => {
    if (!openId) return undefined
    const onKey = (event) => event.key === 'Escape' && close()
    window.addEventListener('keydown', onKey)
    panelRef.current?.focus()
    return () => window.removeEventListener('keydown', onKey)
  }, [openId, close])

  if (!openId) return null

  const band = detection ? bandOf(detection) : null
  const coords = detection ? `${detection.latitude.toFixed(5)}, ${detection.longitude.toFixed(5)}` : ''

  return (
    <div className="drawer-backdrop" onClick={close}>
      <aside
        ref={panelRef}
        className="drawer"
        role="dialog"
        aria-modal="true"
        aria-label="Detection details"
        tabIndex={-1}
        onClick={(event) => event.stopPropagation()}
      >
        <header className="drawer-head">
          <div>
            <p className="eyebrow">Detection</p>
            <h2>{openId}</h2>
          </div>
          <button type="button" className="icon-btn" onClick={close} aria-label="Close details">
            <X size={18} />
          </button>
        </header>

        {!detection ? (
          <p className="muted drawer-body">
            {status === 'loading' ? 'Loading…' : 'This detection is not in the current data window.'}
          </p>
        ) : (
          <div className="drawer-body">
            <section className="drawer-hero">
              <PriorityBadge band={detection.priority_band} />
              <div className="hero-score">
                <span className="hero-number">{Math.round(detection.alert_priority ?? 0)}</span>
                <span className="muted">/ 100 alert priority</span>
              </div>
              <p className="muted">{band.description}</p>
            </section>

            <section>
              <h3 className="section-title">Why this priority</h3>
              <FactorBars detection={detection} />
            </section>

            <section>
              <h3 className="section-title">Detection</h3>
              <dl className="fields">
                <Field label="Detected">{formatTimestamp(detection.detected_at)}</Field>
                <Field label="Location">{formatCoordinates(detection.latitude, detection.longitude)}</Field>
                <Field label="Fire radiative power">{formatNumber(detection.frp, 2)} MW</Field>
                <Field label="Brightness (I4 / I5)">
                  {formatNumber(detection.bright_ti4, 1)} K / {formatNumber(detection.bright_ti5, 1)} K
                </Field>
                <Field label="Sensor">
                  {[detection.instrument, detection.satellite].filter(Boolean).join(' ') || '—'} ·{' '}
                  {detection.daynight === 'N' ? 'night' : 'day'} pass
                </Field>
              </dl>
            </section>

            <section>
              <h3 className="section-title">Source classification</h3>
              <dl className="fields">
                <Field label="Industrial / persistent source">
                  {detection.prediction === 1 ? 'Yes' : 'No'} ({formatPercent(detection.probability_industrial, 1)})
                </Field>
                <Field label="Thermal-only estimate">
                  {formatPercent(detection.probability_industrial_osm_blind, 1)}
                  {detection.probability_source === 'osm_blind' && ' (used: map data unavailable)'}
                </Field>
              </dl>
            </section>

            <section>
              <h3 className="section-title">Persistence (within 1 km)</h3>
              <dl className="fields">
                <Field label="Active days, last 30">{detection.active_days_30d ?? '—'}</Field>
                <Field label="Active days, last 7">{detection.recent_active_days_7d ?? '—'}</Field>
                <Field label="Detections, last 30 days">{detection.total_detections_30d ?? '—'}</Field>
                <Field label="Max FRP, last 30 days">{formatNumber(detection.max_frp_30d, 1)} MW</Field>
              </dl>
            </section>

            <section>
              <h3 className="section-title">Nearby infrastructure (OpenStreetMap)</h3>
              <dl className="fields">
                <Field label="Industrial area">{formatKm(detection.nearest_industrial_km)}</Field>
                <Field label="Power plant">{formatKm(detection.nearest_power_plant_km)}</Field>
                <Field label="Storage tank">{formatKm(detection.nearest_storage_tank_km)}</Field>
                <Field label="Chimney">{formatKm(detection.nearest_chimney_km)}</Field>
                <Field label="Within 2 km">
                  {formatNumber(detection.storage_tank_count_2km)} tanks · {formatNumber(detection.chimney_count_2km)}{' '}
                  chimneys · {formatNumber(detection.substation_count_2km)} substations
                </Field>
              </dl>
            </section>

            <footer className="drawer-actions">
              <CopyButton text={coords} />
              <a
                className="btn btn-ghost btn-sm"
                href={`https://www.google.com/maps/search/?api=1&query=${coords}`}
                target="_blank"
                rel="noreferrer"
              >
                <ExternalLink size={14} aria-hidden="true" />
                Open in Google Maps
              </a>
            </footer>
          </div>
        )}
      </aside>
    </div>
  )
}
