// Shared load-error state: a clear message plus a "Try again" button, so a
// failed or timed-out request never leaves a bare skeleton or a blank page.
// Used by pages that fetch from the API (see the 8–10s fetch timeout in api.ts).
import { useLang } from '../i18n'

export default function LoadError({
  message,
  onRetry,
}: {
  message?: string
  onRetry?: () => void
}) {
  const { t } = useLang()
  return (
    <div className="alert alert-error" role="alert">
      <p>{message || t('common.loadError')}</p>
      {onRetry && (
        <button className="btn btn-outline btn-sm mt-3" onClick={onRetry}>
          {t('common.retry')}
        </button>
      )}
    </div>
  )
}
