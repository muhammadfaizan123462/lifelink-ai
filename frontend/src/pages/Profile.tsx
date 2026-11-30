import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { useAuth } from '../auth'
import { bloodApi, formatDate, formatDateTime, healthLabApi, organApi, plural, BloodRequest, Screening, OrganConsent } from '../api'
import EmptyState from '../components/EmptyState'
import { StatusBadge } from '../components/Badge'

export default function Profile() {
  const { user, loading: authLoading } = useAuth()
  const [requests, setRequests] = useState<BloodRequest[]>([])
  const [screenings, setScreenings] = useState<Screening[]>([])
  const [consent, setConsent] = useState<OrganConsent | null>(null)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    if (!user) return
    setLoading(true)
    Promise.allSettled([
      bloodApi.listRequests({}).then((r) => setRequests(r.filter((x) => x.id))),
      healthLabApi.myScreenings().then(setScreenings),
      organApi.myConsent().then(setConsent),
    ]).catch(() => {}).finally(() => setLoading(false))
  }, [user])

  if (authLoading) {
    return <p className="text-sm text-gray-500">Loading…</p>
  }
  if (!user) {
    return <EmptyState title="Please log in" body="Your profile is only available when logged in." action={<Link to="/login" className="btn btn-primary">Log in</Link>} />
  }

  return (
    <div>
      <h1 className="text-2xl font-bold mb-4">My Profile</h1>
      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div className="card">
          <h2 className="font-semibold mb-2">Account</h2>
          <dl className="text-sm space-y-1">
            <div><span className="text-gray-500">Name: </span>{user.name}</div>
            <div><span className="text-gray-500">Role: </span>{user.role}</div>
            <div><span className="text-gray-500">City: </span>{user.city || '—'}</div>
            <div><span className="text-gray-500">Verified: </span>{user.is_verified ? 'Yes' : 'No'}</div>
          </dl>
          <div className="mt-3 flex gap-2 flex-wrap">
            <Link to="/blood/register" className="btn btn-outline">My donor profile</Link>
            <Link to="/organ" className="btn btn-outline">Organ consent</Link>
          </div>
        </div>
        <div className="card">
          <h2 className="font-semibold mb-2">Organ consent</h2>
          {loading ? (
            <p className="text-sm text-gray-500">Loading...</p>
          ) : consent ? (
            <p className="text-sm">Status: <StatusBadge status={consent.consent_status} />{consent.referred_institution ? ` — ${consent.referred_institution}` : ''}{consent.consent_recorded_at ? ` · recorded ${formatDate(consent.consent_recorded_at)}` : ''}</p>
          ) : (
            <p className="text-sm text-gray-500">No organ consent record yet.</p>
          )}
        </div>
      </div>

      <h2 className="text-xl font-bold mt-6 mb-3">My blood requests</h2>
      {loading ? (
        <p className="text-sm text-gray-500">Loading...</p>
      ) : requests.length === 0 ? (
        <EmptyState title="No blood requests" body="Requests you created will appear here." action={<Link to="/blood/request" className="btn btn-primary">Request blood</Link>} />
      ) : (
        <div className="space-y-2">
          {requests.map((r) => (
            <Link key={r.id} to={`/blood/requests/${r.id}`} className="card block no-underline">
              <span className="font-semibold text-gray-900">{r.blood_group} — {plural(r.units, 'unit')}</span>{' '}
              <StatusBadge status={r.status} />
              <span className="text-sm text-gray-500"> · {r.city} · {r.hospital_name || ''}</span>
            </Link>
          ))}
        </div>
      )}

      <h2 className="text-xl font-bold mt-6 mb-3">My health screenings</h2>
      {loading ? (
        <p className="text-sm text-gray-500">Loading...</p>
      ) : screenings.length === 0 ? (
        <EmptyState title="No screenings yet" action={<Link to="/health-lab" className="btn btn-primary">Open AI Health Lab</Link>} />
      ) : (
        <div className="space-y-2">
          {screenings.map((s) => (
            <div key={s.id} className="card text-sm">
              <span className="font-semibold">{s.screener_id}</span> — <StatusBadge status={s.result_band || '—'} />
              <span className="text-gray-500">{s.created_at ? ` · ${formatDateTime(s.created_at)}` : ''}</span>
              {s.doctor_review_requested && <span className="text-teal-700"> · Doctor review requested ({s.doctor_review_status || 'pending'})</span>}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
