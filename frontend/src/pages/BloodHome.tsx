import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { bloodApi, BloodRequest, formatDateTime, plural } from '../api'
import { BloodDisclaimer } from '../components/BloodDisclaimer'
import Badge, { StatusBadge } from '../components/Badge'
import EmptyState from '../components/EmptyState'
import PageHeader from '../components/PageHeader'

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
      <PageHeader
        title="Blood Donation"
        sub="Donors and patients, connected through hospitals — never directly with private contact details."
        actions={
          <>
            <Link to="/blood/request" className="btn btn-primary">Request Blood</Link>
            <Link to="/blood/register" className="btn btn-secondary">Register as Donor</Link>
            <Link to="/blood/find" className="btn btn-secondary">Find Donors</Link>
          </>
        }
      />
      <BloodDisclaimer />
      {error && <div className="alert alert-error mb-4">{error}</div>}
      <h2 className="section-title mb-3">
        Open requests{!loading && requests.length > 0 ? ` (${requests.length})` : ''}
      </h2>
      {loading ? (
        <div className="space-y-2" role="status" aria-label="Loading"><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
      ) : requests.length === 0 ? (
        <EmptyState title="No open requests" body="Open blood requests will appear here." />
      ) : (
        <div className="space-y-2">
          {sorted.map((r) => (
            <Link key={r.id} to={`/blood/requests/${r.id}`} className="card card-link block no-underline">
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
