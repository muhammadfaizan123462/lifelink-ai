import { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { bloodApi, formatDateTime, plural, BloodRequest, StatusHistoryItem } from '../api'
import { BloodDisclaimer } from '../components/BloodDisclaimer'
import { StatusBadge } from '../components/Badge'
import { useAuth } from '../auth'

export default function BloodRequestDetails() {
  const { id } = useParams()
  const { user } = useAuth()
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
      setError(err instanceof Error ? err.message : 'Failed to load request')
    } finally {
      setLoadingHistory(false)
    }
  }
  useEffect(() => { load() }, [id])

  const respond = async (status: string) => {
    if (!id) return
    try {
      await bloodApi.respond(id, { status, notes })
      setMsg(`Response recorded: ${status}`)
      load()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to respond')
    }
  }
  const close = async (status: string) => {
    if (!id) return
    try {
      await bloodApi.close(id, { status })
      setMsg(`Request ${status}`)
      load()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to close request')
    }
  }

  if (error && !req) return <div className="alert alert-error">{error}</div>
  if (!req) return <div className="card" role="status" aria-label="Loading"><div className="skeleton h-6 w-1/2 mb-3" /><div className="skeleton h-4 w-full mb-2" /><div className="skeleton h-4 w-3/4" /></div>

  const isOwner = user && req && (user.id === (req as unknown as { requester_id?: number }).requester_id)
  const canClose = isOwner || user?.role === 'admin' || user?.role === 'hospital_staff'

  return (
    <div>
      <h1 className="page-title mb-1">Blood Request — {req.blood_group}</h1>
      <BloodDisclaimer />
      {error && <div className="alert alert-error mb-3">{error}</div>}
      {msg && <div className="alert alert-success mb-3">{msg}</div>}
      <div className="card mb-4">
        <div className="flex gap-2 flex-wrap items-center">
          <span className="font-bold text-red-700 text-xl">{req.blood_group}</span>
          <span className="font-semibold">{plural(req.units, 'unit')}</span>
          <StatusBadge status={req.status} /> <StatusBadge status={req.urgency} />
        </div>
        <dl className="text-sm mt-3 space-y-1">
          <div><span className="text-gray-500">Patient ref: </span>{req.patient_ref || '—'}</div>
          <div><span className="text-gray-500">Hospital: </span>{req.hospital_name || '—'}</div>
          <div><span className="text-gray-500">Department: </span>{req.department || '—'}</div>
          <div><span className="text-gray-500">City: </span>{req.city}</div>
          <div><span className="text-gray-500">Required by: </span>{req.required_at ? formatDateTime(req.required_at) : '—'}</div>
          <div><span className="text-gray-500">Created: </span>{req.created_at ? formatDateTime(req.created_at) : '—'}</div>
        </dl>
      </div>

      <h2 className="text-lg font-bold tracking-tight mb-2">Status timeline</h2>
      <div className="card mb-4">
        {loadingHistory ? (
          <div className="space-y-2" role="status" aria-label="Loading"><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
        ) : history.length === 0 ? (
          <p className="text-sm text-gray-500">Status: {req.status} (no recorded transitions yet).</p>
        ) : (
          <ol className="text-sm space-y-1">
            {history.map((h, i) => (
              <li key={i}>• {h.old_status ? `${h.old_status} → ` : ''}<strong>{h.new_status}</strong>{h.changed_at ? ` — ${formatDateTime(h.changed_at)}` : ''}</li>
            ))}
          </ol>
        )}
      </div>

      <h2 className="text-lg font-bold tracking-tight mb-2">Donor responses</h2>
      <div className="card mb-4">
        {!req.responses || req.responses.length === 0 ? (
          <p className="text-sm text-gray-500">No donor responses yet.</p>
        ) : (
          <ul className="text-sm space-y-1">
            {req.responses.map((r) => (
              <li key={r.id}>{r.donor_name || `Donor ${r.donor_id}`} — <StatusBadge status={r.status} />{r.responded_at ? ` · ${formatDateTime(r.responded_at)}` : ''} {r.notes ? `· ${r.notes}` : ''}</li>
            ))}
          </ul>
        )}
      </div>

      {user && req.status === 'open' && (
        <div className="card">
          <h2 className="font-semibold mb-2">Respond to this request</h2>
          <input className="input mb-2" placeholder="Notes (optional)" value={notes} onChange={(e) => setNotes(e.target.value)} />
          <div className="flex gap-2 flex-wrap">
            <button className="btn btn-primary" onClick={() => respond('accepted')}>Accept</button>
            <button className="btn btn-outline" onClick={() => respond('declined')}>Decline</button>
            {canClose && (
              <>
                <button className="btn btn-primary" onClick={() => close('fulfilled')}>Mark fulfilled</button>
                <button className="btn btn-outline" onClick={() => close('cancelled')}>Cancel request</button>
              </>
            )}
          </div>
        </div>
      )}
    </div>
  )
}
