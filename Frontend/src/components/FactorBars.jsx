import { FACTORS } from '../lib/priority'

/** Explains an alert priority: one bar per factor (0-1). */
export default function FactorBars({ detection }) {
  return (
    <ul className="factors">
      {FACTORS.map((factor) => {
        const value = Number(detection[factor.key] ?? 0)
        return (
          <li key={factor.key} className="factor">
            <div className="factor-head">
              <span title={factor.help}>
                {factor.label}
                {factor.weight && <span className="factor-weight">× {factor.weight}</span>}
              </span>
              <strong>{value.toFixed(2)}</strong>
            </div>
            <div
              className="meter"
              role="meter"
              aria-valuemin={0}
              aria-valuemax={1}
              aria-valuenow={value}
              aria-label={factor.label}
            >
              <div className="meter-fill" style={{ width: `${Math.round(value * 100)}%` }} />
            </div>
            <p className="factor-help">{factor.help}</p>
          </li>
        )
      })}
    </ul>
  )
}
