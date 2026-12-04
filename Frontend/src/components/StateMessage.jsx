import { Inbox, LoaderCircle, RefreshCw, WifiOff } from 'lucide-react'

const ICONS = {
  loading: LoaderCircle,
  error: WifiOff,
  empty: Inbox,
}

export default function StateMessage({ kind, title, message, onRetry, compact = false }) {
  const Icon = ICONS[kind] || Inbox

  return (
    <div
      className={`state-message state-${kind} ${compact ? 'state-compact' : ''}`}
      role={kind === 'error' ? 'alert' : 'status'}
    >
      <Icon size={compact ? 20 : 28} className={kind === 'loading' ? 'spin' : undefined} aria-hidden="true" />
      <h3>{title}</h3>
      {message && <p>{message}</p>}
      {onRetry && (
        <button type="button" className="btn btn-secondary" onClick={onRetry}>
          <RefreshCw size={14} aria-hidden="true" />
          Retry
        </button>
      )}
    </div>
  )
}
