import { Inbox, LoaderCircle, RefreshCw, WifiOff } from 'lucide-react'

const ICONS = {
  loading: LoaderCircle,
  error: WifiOff,
  empty: Inbox,
}

export default function StateMessage({ kind, title, message, onRetry }) {
  const Icon = ICONS[kind] || Inbox

  return (
    <div className={`state-message state-${kind}`} role={kind === 'error' ? 'alert' : 'status'}>
      <Icon size={28} className={kind === 'loading' ? 'spin' : undefined} />
      <h3>{title}</h3>
      {message && <p>{message}</p>}
      {onRetry && (
        <button type="button" className="panel-button" onClick={onRetry}>
          <RefreshCw size={14} />
          Retry
        </button>
      )}
    </div>
  )
}
