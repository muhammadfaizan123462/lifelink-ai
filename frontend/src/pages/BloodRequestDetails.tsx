import { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { bloodApi, formatDateTime, BloodRequest, StatusHistoryItem } from '../api'
import { BloodDisclaimer } from '../components/BloodDisclaimer'
import { StatusBadge } from '../components/Badge'
import { useAuth } from '../auth'
import { useLang } from '../i18n'
import LoadError from '../components/LoadError'

export default function BloodRequestDetails() {
  const { id } = useParams()
  const { user } = useAuth()
  const { t } = useLang()
  const [req, setReq] = useState<BloodRequest | null>(null)
  const [history, setHistory] = useState<StatusHistoryItem[]>([])
  const [loadingHistory, setLoadingHistory] = useState(true)
  const [error, setError] = useState('')
  const [msg, setMsg] = useState('')
  const [notes, setNotes] = useState('')

  const load = async () => {
    if (!id) return
    setLoadingHistory(true)
    try {
      setReq(await bloodApi.getRequest(id))
      setHistory(await bloodApi.history(id))
    } catch (err) {
      setError(err instanceof Error ? err.message : t('auth.loadFailed'))
    } finally {
      setLoadingHistory(false)
    }
  }
  useEffect(() => { load() }, [id])

  const respond = async (status: string) => {
    if (!id) return
    try {
      await bloodApi.respond(id, { status, notes })
      setMsg(t('auth.responseRecorded', { status }))
      load()
    } catch (err) {
      setError(err instanceof Error ? err.message : t('auth.respondFailed'))
    }
  }
  const close = async (status: string) => {
    if (!id) return
    try {
      await bloodApi.close(id, { status })
      setMsg(t('auth.requestStatus', { status }))
      load()
    } catch (err) {
      setError(err instanceof Error ? err.message : t('auth.closeFailed'))
    }
  }

  if (error && !req) return <LoadError message={error} onRetry={load} />
  if (!req) return <div className="card" role="status" aria-label="Loading"><div className="skeleton h-6 w-1/2 mb-3" /><div className="skeleton h-4 w-full mb-2" /><div className="skeleton h-4 w-3/4" /></div>

  const isOwner = user && req && (user.id === (req as unknown as { requester_id?: number }).requester_id)
  const canClose = isOwner || user?.role === 'admin' || user?.role === 'hospital_staff'
  const unitsLabel = t(req.units === 1 ? 'auth.unit' : 'auth.units', { count: req.units })
  // WhatsApp share: prefilled message carries only the blood group, units,
  // hospital, city and request reference — never a phone number or personal
  // details. wa.me with a URL-encoded text param.
  const shareText = t('auth.shareMessage', {
    group: req.blood_group,
    units: req.units,
    hospital: req.hospital_name || '—',
    city: req.city,
    id: req.id,
  })
  const shareUrl = `https://wa.me/?text=${encodeURIComponent(shareText)}`

  return (
    <div>
      <h1 className="page-title mb-1">{t('auth.bloodRequestTitle')} — {req.blood_group}</h1>
      <BloodDisclaimer />
      {error && <div className="alert alert-error mb-3">{error}</div>}
      {msg && <div className="alert alert-success mb-3">{msg}</div>}
      <div className="card mb-4">
        <div className="flex gap-2 flex-wrap items-center">
          <span className="font-bold text-red-700 text-xl">{req.blood_group}</span>
          <span className="font-semibold">{unitsLabel}</span>
          <StatusBadge status={req.status} /> <StatusBadge status={req.urgency} />
        </div>
        <dl className="text-sm mt-3 space-y-1">
          <div><span className="text-gray-500">{t('auth.patientRef')}: </span>{req.patient_ref || '—'}</div>
          <div><span className="text-gray-500">{t('auth.hospital')}: </span>{req.hospital_name || '—'}</div>
          <div><span className="text-gray-500">{t('auth.department')}: </span>{req.department || '—'}</div>
          <div><span className="text-gray-500">{t('auth.city')}: </span>{req.city}</div>
          <div><span className="text-gray-500">{t('auth.requiredBy')}: </span>{req.required_at ? formatDateTime(req.required_at) : '—'}</div>
          <div><span className="text-gray-500">{t('auth.created')}: </span>{req.created_at ? formatDateTime(req.created_at) : '—'}</div>
        </dl>
        <div className="mt-4 flex gap-2 flex-wrap items-center">
          <a className="btn btn-primary btn-sm" href={shareUrl} target="_blank" rel="noreferrer">{t('auth.shareWhatsapp')}</a>
          <a className="btn btn-outline btn-sm" href="tel:1122">{t('common.callRescue')}</a>
        </div>
        <p className="text-xs text-gray-500 mt-2">{t('auth.shareNote')}</p>
        <p className="text-xs text-gray-500 mt-1">{t('auth.emergencyCallNote')}</p>
      </div>

      <h2 className="text-lg font-bold tracking-tight mb-2">{t('auth.statusTimeline')}</h2>
      <div className="card mb-4">
        {loadingHistory ? (
          <div className="space-y-2" role="status" aria-label="Loading"><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
        ) : history.length === 0 ? (
          <p className="text-sm text-gray-500">{t('auth.noHistory', { status: req.status })}</p>
        ) : (
          <ol className="text-sm space-y-1">
            {history.map((h, i) => (
              <li key={i}>• {h.old_status ? `${h.old_status} → ` : ''}<strong>{h.new_status}</strong>{h.changed_at ? ` — ${formatDateTime(h.changed_at)}` : ''}</li>
            ))}
          </ol>
        )}
      </div>

      <h2 className="text-lg font-bold tracking-tight mb-2">{t('auth.donorResponses')}</h2>
      <div className="card mb-4">
        {!req.responses || req.responses.length === 0 ? (
          <p className="text-sm text-gray-500">{t('auth.noDonorResponses')}</p>
        ) : (
          <ul className="text-sm space-y-1">
            {req.responses.map((r) => (
              <li key={r.id}>{r.donor_name || t('auth.donorFallback', { id: r.donor_id })} — <StatusBadge status={r.status} />{r.responded_at ? ` · ${formatDateTime(r.responded_at)}` : ''} {r.notes ? `· ${r.notes}` : ''}</li>
            ))}
          </ul>
        )}
      </div>

      {user && req.status === 'open' && (
        <div className="card">
          <h2 className="font-semibold mb-2">{t('auth.respondTitle')}</h2>
          <input className="input mb-2" placeholder={t('auth.notesPlaceholder')} value={notes} onChange={(e) => setNotes(e.target.value)} />
          <div className="flex gap-2 flex-wrap">
            <button className="btn btn-primary" onClick={() => respond('accepted')}>{t('auth.accept')}</button>
            <button className="btn btn-outline" onClick={() => respond('declined')}>{t('auth.decline')}</button>
            {canClose && (
              <>
                <button className="btn btn-primary" onClick={() => close('fulfilled')}>{t('auth.markFulfilled')}</button>
                <button className="btn btn-outline" onClick={() => close('cancelled')}>{t('auth.cancelRequest')}</button>
              </>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
