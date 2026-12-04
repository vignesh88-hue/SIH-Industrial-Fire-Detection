import { ArrowRight, BrainCircuit, Clock, Database, Map as MapIcon, Satellite, Siren } from 'lucide-react'
import { useData } from '../data/context'
import { BANDS, FACTORS } from '../lib/priority'
import { formatNumber } from '../lib/format'

const STEPS = [
  { icon: Satellite, title: 'Detect', text: 'NASA FIRMS VIIRS (375 m) active-fire detections over Gujarat, refreshed on a schedule.' },
  { icon: Clock, title: 'Persistence', text: 'How often the same spot (1 km) burned in the last 30 and 7 days, and how hot.' },
  { icon: MapIcon, title: 'Context', text: 'Distance to industrial land, power plants, storage tanks and chimneys from OpenStreetMap.' },
  { icon: BrainCircuit, title: 'Classify', text: 'Random Forest estimates whether the fire is a routine industrial / persistent source.' },
  { icon: Siren, title: 'Prioritise', text: 'Alert priority ranks what operators should check first.' },
]

const FEATURE_LABELS = {
  frp: 'Fire radiative power',
  bright_ti4: 'Brightness I4',
  bright_ti5: 'Brightness I5',
  is_night: 'Night pass',
  max_frp_30d: 'Max FRP, 30 days',
  mean_frp_30d: 'Mean FRP, 30 days',
  recent_mean_frp_7d: 'Mean FRP, 7 days',
  active_days_30d: 'Active days, 30',
  active_day_ratio_30d: 'Active-day ratio, 30',
  total_detections_30d: 'Detections, 30 days',
  recent_active_days_7d: 'Active days, 7',
  recent_detections_7d: 'Detections, 7 days',
  nearest_industrial_km: 'Nearest industrial area',
  nearest_power_plant_km: 'Nearest power plant',
  nearest_storage_tank_km: 'Nearest storage tank',
  nearest_chimney_km: 'Nearest chimney',
  storage_tank_count_2km: 'Storage tanks within 2 km',
  chimney_count_2km: 'Chimneys within 2 km',
  substation_count_2km: 'Substations within 2 km',
}

/** Single-series horizontal bars (no legend needed: the title names the series). */
function HBars({ items, max = 1, format = (v) => v.toFixed(2), label }) {
  return (
    <ul className="hbars" aria-label={label}>
      {items.map((item) => (
        <li key={item.name}>
          <span className="hbar-label">{item.name}</span>
          <span className="hbar-track">
            <span className="hbar-fill" style={{ width: `${(item.value / max) * 100}%` }} />
          </span>
          <span className="hbar-value">{format(item.value)}</span>
        </li>
      ))}
    </ul>
  )
}

export default function Methodology() {
  const { model } = useData()
  const metrics = model?.metrics
  const importances = model?.model?.feature_importances?.slice(0, 8) || []

  return (
    <div className="page page-narrow">
      <header className="page-head">
        <div>
          <h1>Methodology</h1>
          <p className="muted">
            How a satellite hotspot becomes a ranked alert, and how far the model can be trusted.
          </p>
        </div>
      </header>

      <section className="card">
        <h2>Pipeline</h2>
        <ol className="flow">
          {STEPS.map(({ icon: Icon, title, text }, i) => (
            <li key={title} className="flow-step">
              <div className="flow-icon">
                <Icon size={18} aria-hidden="true" />
              </div>
              <div>
                <strong>
                  {i + 1}. {title}
                </strong>
                <p className="muted">{text}</p>
              </div>
              {i < STEPS.length - 1 && <ArrowRight className="flow-arrow" size={16} aria-hidden="true" />}
            </li>
          ))}
        </ol>
      </section>

      <section className="card">
        <h2>Alert priority</h2>
        <p className="formula">
          priority = 100 × <em>not routine</em> × (0.25 × <em>novelty</em> + 0.35 × <em>intensity</em> + 0.40 ×{' '}
          <em>hazard</em>)
        </p>
        <dl className="definitions">
          {FACTORS.map((f) => (
            <div key={f.key}>
              <dt>{f.label}</dt>
              <dd>{f.help}</dd>
            </div>
          ))}
        </dl>
        <table className="data-table compact">
          <thead>
            <tr>
              <th>Band</th>
              <th className="num">Score</th>
              <th>Meaning</th>
            </tr>
          </thead>
          <tbody>
            {BANDS.map((b, i) => (
              <tr key={b.id}>
                <td>
                  <span className="legend-dot" style={{ background: b.color }} aria-hidden="true" /> {b.id}
                </td>
                <td className="num">{i === 0 ? `≥ ${b.min}` : `${b.min}–${BANDS[i - 1].min - 1}`}</td>
                <td>{b.description}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </section>

      <section className="card">
        <h2>Classifier evaluation</h2>
        {!metrics ? (
          <p className="muted">Evaluation report not available from the API.</p>
        ) : (
          <>
            <p className="muted">
              {metrics.validation}. Labels: {metrics.labels.method}. {formatNumber(metrics.samples.labelled)} labelled
              detections ({formatNumber(metrics.samples.industrial)} industrial, {formatNumber(metrics.samples.non_industrial)}{' '}
              not), {formatNumber(metrics.samples.abstained)} left to the model.
            </p>
            <h3 className="section-title">ROC-AUC on unseen areas, by feature set</h3>
            <HBars
              label="ROC-AUC by feature set"
              items={metrics.ablation.map((a) => ({ name: a.name, value: a.roc_auc }))}
            />
            <p className="muted small">FRP-only baseline: {metrics.baselines.frp_only_roc_auc.toFixed(3)}. 0.5 = chance.</p>

            <div className="callout">
              <strong>Reading these numbers honestly.</strong>
              <ul>
                {metrics.notes.map((note) => (
                  <li key={note}>{note}</li>
                ))}
              </ul>
            </div>
          </>
        )}
      </section>

      {importances.length > 0 && (
        <section className="card">
          <h2>What the production model relies on</h2>
          <p className="muted">Top features by Random Forest importance. Location is not a feature.</p>
          <HBars
            label="Feature importance"
            max={importances[0].importance}
            items={importances.map((f) => ({ name: FEATURE_LABELS[f.feature] || f.feature, value: f.importance }))}
            format={(v) => v.toFixed(3)}
          />
        </section>
      )}

      <section className="card">
        <h2>Data sources and limitations</h2>
        <ul className="plain-list">
          <li>
            <Database size={15} aria-hidden="true" /> NASA FIRMS VIIRS NOAA-21 near-real-time active fires (375 m).
          </li>
          <li>
            <Database size={15} aria-hidden="true" /> OpenStreetMap infrastructure via the Overpass API (coverage varies;
            missing data falls back to the thermal-only model).
          </li>
          <li>No confirmed-incident ground truth exists yet; metrics measure agreement with the labelling rule.</li>
          <li>Cloud cover and satellite overpass timing can hide short-lived fires.</li>
        </ul>
      </section>
    </div>
  )
}
