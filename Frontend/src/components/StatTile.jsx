export default function StatTile({ label, value, hint, accent, icon: Icon }) {
  return (
    <div className="stat-tile">
      <div className="stat-label">
        {accent && <span className="stat-swatch" style={{ background: accent }} aria-hidden="true" />}
        {Icon && <Icon size={14} aria-hidden="true" />}
        {label}
      </div>
      <div className="stat-value">{value}</div>
      {hint && <div className="stat-hint">{hint}</div>}
    </div>
  )
}
