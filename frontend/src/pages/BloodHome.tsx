import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { bloodApi, BloodRequest, formatDateTime, plural } from '../api'
import { BloodDisclaimer } from '../components/BloodDisclaimer'
import Badge, { StatusBadge } from '../components/Badge'
import EmptyState from '../components/EmptyState'

function isUrgent(r: BloodRequest) {
  return r.urgency === 'critical' || r.urgency === 'high'
}

export default function BloodHome() {
  const [requests, setRequests] = useState<BloodRequest[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')

  useEffect(() => {
    bloodApi.listRequests({ status: 'open' })
      .then(setRequests)
      .catch((e) => setError(e instanceof Error ? e.message : 'Failed to load'))
      .finally(() => setLoading(false))
  }, [])

  // DEDUP: one list, urgent first, each urgent request badged in place.
  // The old page rendered every urgent request twice — once under
  // "Urgent open requests" and again under "All open requests" — and its
  // urgent section even fell back to the full list when nothing was urgent.
  // A single list makes duplication impossible by construction, and the
  // "Urgent" badge keeps urgent requests visible without a second section.
  const sorted = [...requests].sort((a, b) => Number(isUrgent(b)) - Number(isUrgent(a)))

  return (
    <div>
      <h1 className="text-2xl font-bold mb-1">Blood Donation</h1>
      <p className="text-gray-500 mb-4">Donors and patients, connected through hospitals — never directly with private contact details.</p>
      <BloodDisclaimer />
      <div className="flex gap-2 flex-wrap mb-6">
        <Link to="/blood/register" className="btn btn-primary">Register as Donor</Link>
        <Link to="/blood/request" className="btn btn-teal">Request Blood</Link>
        <Link to="/blood/find" className="btn btn-outline">Find Donors</Link>
      </div>
      {error && <div className="bg-red-50 text-red-700 text-sm p-2 rounded mb-4">{error}</div>}
      <h2 className="text-xl font-bold mb-3">
        Open requests{!loading && requests.length > 0 ? ` (${requests.length})` : ''}
      </h2>
      {loading ? (
        <p className="text-sm text-gray-500">Loading…</p>
      ) : requests.length === 0 ? (
        <EmptyState title="No open requests" body="Open blood requests will appear here." />
      ) : (
        <div className="space-y-2">
          {sorted.map((r) => (
            <Link key={r.id} to={`/blood/requests/${r.id}`} className="card block no-underline">
              <span className="font-bold text-red-700">{r.blood_group}</span>{' '}
              <span className="font-semibold text-gray-900">{plural(r.units, 'unit')} — {r.hospital_name || r.city}</span>{' '}
              {isUrgent(r) && <Badge tone="red">Urgent</Badge>}{' '}
              <StatusBadge status={r.status} />
              <span className="text-sm text-gray-500 block">
                {r.city} · needed {r.required_at ? formatDateTime(r.required_at) : 'as soon as possible'}
              </span>
            </Link>
          ))}
        </div>
      )}
    </div>
  )
}
