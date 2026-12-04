import { useCallback, useMemo, useRef, useState } from 'react'
import { Table2 } from 'lucide-react'
import { BANDS } from '../lib/priority'
import { formatNumber, formatShortDate } from '../lib/format'

const HEIGHT = 240
const MARGIN = { top: 12, right: 12, bottom: 28, left: 36 }
const MAX_BAR = 24
const GAP = 2 // surface gap between stacked segments
const RADIUS = 4

// Bottom-up stacking order: routine at the base, critical on top.
const STACK = [...BANDS].reverse()

/** Callback ref + width, re-attached whenever the measured element remounts. */
function useWidth() {
  const [width, setWidth] = useState(640)
  const observer = useRef(null)
  const ref = useCallback((node) => {
    observer.current?.disconnect()
    observer.current = null
    if (node) {
      observer.current = new ResizeObserver(([entry]) => setWidth(Math.max(320, entry.contentRect.width)))
      observer.current.observe(node)
    }
  }, [])
  return [ref, width]
}

function niceMax(value) {
  if (value <= 5) return 5
  const magnitude = 10 ** Math.floor(Math.log10(value))
  const step = [1, 2, 2.5, 5, 10].map((m) => m * magnitude).find((s) => value / s <= 5)
  return Math.ceil(value / step) * step
}

/** Top-rounded rect path (square at the bottom). */
function columnPath(x, y, w, h, r) {
  const radius = Math.min(r, h, w / 2)
  return `M${x},${y + h} V${y + radius} Q${x},${y} ${x + radius},${y} H${x + w - radius} Q${x + w},${y} ${x + w},${y + radius} V${y + h} Z`
}

export default function DailyChart({ days }) {
  const [ref, width] = useWidth()
  const [hover, setHover] = useState(null)
  const [showTable, setShowTable] = useState(false)

  const { max, ticks } = useMemo(() => {
    const top = niceMax(Math.max(1, ...days.map((d) => d.total)))
    return { max: top, ticks: [0, 0.25, 0.5, 0.75, 1].map((f) => Math.round(top * f)) }
  }, [days])

  const plotW = width - MARGIN.left - MARGIN.right
  const plotH = HEIGHT - MARGIN.top - MARGIN.bottom
  const band = plotW / Math.max(days.length, 1)
  const barW = Math.min(MAX_BAR, band * 0.7)
  const y = (v) => plotH - (v / max) * plotH
  const labelEvery = Math.ceil(days.length / Math.max(1, Math.floor(plotW / 56)))

  return (
    <figure className="chart">
      <div className="chart-head">
        <ul className="legend" aria-label="Priority bands">
          {BANDS.map((b) => (
            <li key={b.id}>
              <span className="legend-swatch" style={{ background: b.color }} aria-hidden="true" />
              {b.id}
            </li>
          ))}
        </ul>
        <button
          type="button"
          className="btn btn-ghost btn-sm"
          aria-pressed={showTable}
          onClick={() => setShowTable((v) => !v)}
        >
          <Table2 size={14} aria-hidden="true" />
          {showTable ? 'Show chart' : 'Show table'}
        </button>
      </div>

      {showTable ? (
        <div className="table-wrap chart-table">
          <table className="data-table">
            <thead>
              <tr>
                <th>Date</th>
                {BANDS.map((b) => (
                  <th key={b.id} className="num">
                    {b.id}
                  </th>
                ))}
                <th className="num">Total</th>
              </tr>
            </thead>
            <tbody>
              {days.map((d) => (
                <tr key={d.date}>
                  <td>{formatShortDate(d.date)}</td>
                  {BANDS.map((b) => (
                    <td key={b.id} className="num">
                      {d.priority[b.id] || 0}
                    </td>
                  ))}
                  <td className="num">
                    <strong>{d.total}</strong>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : (
        <div ref={ref} className="chart-canvas" onPointerLeave={() => setHover(null)}>
          <svg width={width} height={HEIGHT} role="img" aria-label="Detections per day by priority band">
            <g transform={`translate(${MARGIN.left},${MARGIN.top})`}>
              {ticks.map((t) => (
                <g key={t} transform={`translate(0,${y(t)})`}>
                  <line x2={plotW} className={t === 0 ? 'axis-base' : 'axis-grid'} />
                  <text x={-8} dy="0.32em" textAnchor="end" className="axis-tick">
                    {t}
                  </text>
                </g>
              ))}

              {days.map((d, i) => {
                const x = i * band + (band - barW) / 2
                let base = 0
                const segments = STACK.map((b) => ({ band: b, value: d.priority[b.id] || 0 })).filter((s) => s.value)
                const active = hover === i

                return (
                  <g
                    key={d.date}
                    tabIndex={0}
                    role="button"
                    aria-label={`${formatShortDate(d.date)}: ${d.total} detections`}
                    onPointerEnter={() => setHover(i)}
                    onFocus={() => setHover(i)}
                    onBlur={() => setHover(null)}
                    className="chart-column"
                  >
                    <rect x={i * band} y={0} width={band} height={plotH} fill="transparent" />
                    {segments.map((s, k) => {
                      const top = base + s.value
                      const y0 = y(base)
                      const y1 = y(top)
                      base = top
                      const h = Math.max(0, y0 - y1 - (k > 0 ? GAP : 0))
                      const isTop = k === segments.length - 1
                      return isTop ? (
                        <path
                          key={s.band.id}
                          d={columnPath(x, y1, barW, h, RADIUS)}
                          fill={s.band.color}
                          opacity={hover === null || active ? 1 : 0.55}
                        />
                      ) : (
                        <rect
                          key={s.band.id}
                          x={x}
                          y={y1}
                          width={barW}
                          height={h}
                          fill={s.band.color}
                          opacity={hover === null || active ? 1 : 0.55}
                        />
                      )
                    })}
                    {i % labelEvery === 0 && (
                      <text x={i * band + band / 2} y={plotH + 18} textAnchor="middle" className="axis-tick">
                        {formatShortDate(d.date)}
                      </text>
                    )}
                  </g>
                )
              })}
            </g>
          </svg>

          {hover !== null && days[hover] && (
            <div
              className="tooltip"
              style={{
                left: Math.min(width - 180, Math.max(0, MARGIN.left + hover * band + band / 2 - 90)),
                top: 4,
              }}
            >
              <div className="tooltip-title">{formatShortDate(days[hover].date)}</div>
              {BANDS.map((b) => (
                <div key={b.id} className="tooltip-row">
                  <span className="tooltip-key" style={{ background: b.color }} aria-hidden="true" />
                  <strong>{formatNumber(days[hover].priority[b.id] || 0)}</strong>
                  <span>{b.id}</span>
                </div>
              ))}
              <div className="tooltip-total">
                <strong>{days[hover].total}</strong> total
              </div>
            </div>
          )}
        </div>
      )}
    </figure>
  )
}
