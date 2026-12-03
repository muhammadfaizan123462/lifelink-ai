import { useEffect, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { bloodApi, chatApi, formatDateTime, trustApi, BloodRequest, BloodResponse, StatusHistoryItem } from '../api'
import { BloodDisclaimer } from '../components/BloodDisclaimer'
import { StatusBadge } from '../components/Badge'
import { useAuth } from '../auth'
import { useLang } from '../i18n'
import LoadError from '../components/LoadError'

// Phase 1 lifecycle: pending -> matching -> contacted -> fulfilled, plus
// cancelled / expired. The respond box is only open while the request is
// active; the old code checked for a status "open" that no longer exists.
const ACTIVE = ['pending', 'matching', 'contacted']

export default function BloodRequestDetails() {
  const { id } = useParams()
  const navigate = useNavigate()
  const { user } = useAuth()
  const { t } = useLang()
  const [req, setReq] = useState<BloodRequest | null>(null)
  const [history, setHistory] = useState<StatusHistoryItem[]>([])
  const [responses, setResponses] = useState<BloodResponse[]>([])
  const [loadingHistory, setLoadingHistory] = useState(true)
  const [error, setError] = useState('')
  const [msg, setMsg] = useState('')
  const [notes, setNotes] = useState('')
  const [showReport, setShowReport] = useState(false)
  const [reportReason, setReportReason] = useState('Suspicious or fake')
  const [reportDetails, setReportDetails] = useState('')
  const [reported, setReported] = useState(false)

  const load = async () => {
    if (!id) return
    setLoadingHistory(true)
    try {
      setReq(await bloodApi.getRequest(id))
      setHistory(await bloodApi.history(id))
      try {
        setResponses(await bloodApi.listResponses(id))
      } catch {
        // Non-privileged visitors (not requester / staff / responding
        // donor) get 403 here — they simply see no responses.
        setResponses([])
      }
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
      setMsg(status === 'completed' ? t('phase1.request.markCompletedDone') : t('auth.responseRecorded', { status }))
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
  const confirmStillNeeded = async () => {
    if (!id) return
    try {
      await bloodApi.confirmStillNeeded(id)
      setMsg(t('phase1.request.confirmStillNeededDone'))
      load()
    } catch (err) {
      setError(err instanceof Error ? err.message : t('auth.closeFailed'))
    }
  }
  const submitReport = async () => {
    if (!id) return
    try {
      await trustApi.submitReport({ target_type: 'blood_request', target_id: Number(id), reason: reportReason, details: reportDetails || undefined })
      setReported(true)
      setShowReport(false)
      setMsg(t('phase1.report.submitted'))
    } catch (err) {
      setError(err instanceof Error ? err.message : t('auth.respondFailed'))
    }
  }
  const messageDonor = async (donorId: number) => {
    if (!id) return
    try {
      const conv = await chatApi.createConversation({ participant_id: donorId, context_type: 'blood_request', context_id: Number(id) })
      navigate(`/chat/${conv.id}`)
    } catch (err) {
      setError(err instanceof Error ? err.message : t('auth.respondFailed'))
    }
  }

  if (error && !req) return <LoadError message={error} onRetry={load} />
  if (!req) return <div className="card" role="status" aria-label="Loading"><div className="skeleton h-6 w-1/2 mb-3" /><div className="skeleton h-4 w-full mb-2" /><div className="skeleton h-4 w-3/4" /></div>

  const isOwner = user && req && user.id === req.requester_id
  const canClose = isOwner || user?.role === 'admin' || user?.role === 'hospital_staff'
  const isActive = ACTIVE.includes(req.status)
  const myResponse = user ? responses.find((r) => r.donor_id === user.id) : undefined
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
          {req.expires_at && isActive && (
            <div><span className="text-gray-500">{t('phase1.request.expires', { date: formatDateTime(req.expires_at) })}</span></div>
          )}
          {req.contact_phone && (
            <div><span className="text-gray-500">{t('blood.request.contactPhone')}: </span>{req.contact_phone}</div>
          )}
        </dl>
        <div className="mt-4 flex gap-2 flex-wrap items-center">
          <a className="btn btn-primary btn-sm" href={shareUrl} target="_blank" rel="noreferrer">{t('auth.shareWhatsapp')}</a>
          <a className="btn btn-outline btn-sm" href="tel:1122">{t('common.callRescue')}</a>
          {user && !isOwner && !reported && (
            <button className="btn btn-outline btn-sm" onClick={() => setShowReport((v) => !v)}>{t('phase1.request.report')}</button>
          )}
          {reported && <span className="text-sm text-gray-500">{t('phase1.request.reported')}</span>}
        </div>
        <p className="text-xs text-gray-500 mt-2">{t('auth.shareNote')}</p>
        <p className="text-xs text-gray-500 mt-1">{t('auth.emergencyCallNote')}</p>
        {showReport && (
          <div className="mt-3 border-t border-gray-100 pt-3">
            <h3 className="font-semibold text-sm mb-2">{t('phase1.report.title')}</h3>
            <label className="label">{t('phase1.report.reason')}</label>
            <select className="input mb-2" value={reportReason} onChange={(e) => setReportReason(e.target.value)}>
              <option value="Suspicious or fake">{t('phase1.report.reasonSuspicious')}</option>
              <option value="Wrong details">{t('phase1.report.reasonWrongDetails')}</option>
              <option value="Abusive behaviour">{t('phase1.report.reasonAbusive')}</option>
              <option value="Other">{t('phase1.report.reasonOther')}</option>
            </select>
            <input className="input mb-2" placeholder={t('phase1.report.detailsPlaceholder')} value={reportDetails} onChange={(e) => setReportDetails(e.target.value)} />
            <button className="btn btn-primary btn-sm" onClick={submitReport}>{t('phase1.report.submit')}</button>
          </div>
        )}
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

      <h2 className="text-lg font-bold tracking-tight mb-2">{t('phase1.request.responsesTitle')}</h2>
      <div className="card mb-4">
        {responses.length === 0 ? (
          <p className="text-sm text-gray-500">{t('phase1.request.noResponses')}</p>
        ) : (
          <ul className="text-sm space-y-2">
            {responses.map((r) => (
              <li key={r.id} className="flex gap-2 flex-wrap items-center">
                <span>{r.donor_name || t('auth.donorFallback', { id: r.donor_id })} — <StatusBadge status={r.status} />{r.responded_at ? ` · ${formatDateTime(r.responded_at)}` : ''} {r.notes ? `· ${r.notes}` : ''}</span>
                {isOwner && r.status === 'accepted' && (
                  <button className="btn btn-outline btn-sm" onClick={() => messageDonor(r.donor_id)}>{t('phase1.request.messageDonor')}</button>
                )}
              </li>
            ))}
          </ul>
        )}
      </div>

      {user && isActive && (
        <div className="card">
          <h2 className="font-semibold mb-2">{t('auth.respondTitle')}</h2>
          <input className="input mb-2" placeholder={t('auth.notesPlaceholder')} value={notes} onChange={(e) => setNotes(e.target.value)} />
          <div className="flex gap-2 flex-wrap">
            <button className="btn btn-primary" onClick={() => respond('accepted')}>{t('auth.accept')}</button>
            <button className="btn btn-outline" onClick={() => respond('declined')}>{t('auth.decline')}</button>
            {myResponse && myResponse.status === 'accepted' && (
              <button className="btn btn-primary" onClick={() => respond('completed')}>{t('phase1.request.markCompleted')}</button>
            )}
            {canClose && (
              <>
                <button className="btn btn-primary" onClick={() => close('fulfilled')}>{t('auth.markFulfilled')}</button>
                <button className="btn btn-outline" onClick={() => close('cancelled')}>{t('auth.cancelRequest')}</button>
                <button className="btn btn-outline" onClick={confirmStillNeeded}>{t('phase1.request.confirmStillNeeded')}</button>
              </>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
