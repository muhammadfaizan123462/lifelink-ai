import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { bloodApi, BloodRequest } from '../api'
import { BloodDisclaimer } from '../components/BloodDisclaimer'
import { DemoBadge, StatusBadge } from '../components/Badge'
import EmptyState from '../components/EmptyState'

export default function BloodHome() {
  const [requests, setRequests] = useState<BloodRequest[]>([])
  const [error, setError] = useState('')

  useEffect(() => {
    bloodApi.listRequests({ status: 'open' }).then(setRequests).catch((e) => setError(e instanceof Error ? e.message : 'Failed to load'))
  }, [])

  const urgent = requests.filter((r) => r.urgency === 'critical' || r.urgency === 'high')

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
      <h2 className="text-xl font-bold mb-3">Urgent open requests</h2>
      {urgent.length === 0 && requests.length === 0 ? (
        <EmptyState title="No open requests" body="Open blood requests will appear here." />
      ) : (
        <div className="space-y-2">
          {(urgent.length ? urgent : requests).map((r) => (
            <Link key={r.id} to={`/blood/requests/${r.id}`} className="card block no-underline">
              <span className="font-bold text-red-700">{r.blood_group}</span>{' '}
              <span className="font-semibold text-gray-900">{r.units} unit(s) — {r.hospital_name || r.city}</span>{' '}
              <StatusBadge status={r.urgency} /> <StatusBadge status={r.status} /> {r.is_demo && <DemoBadge />}
              <span className="text-sm text-gray-500 block">{r.city} · needed {r.required_at || 'as soon as possible'}</span>
            </Link>
          ))}
        </div>
      )}
      <h2 className="text-xl font-bold mt-6 mb-3">All open requests</h2>
      <div className="space-y-2">
        {requests.map((r) => (
          <Link key={r.id} to={`/blood/requests/${r.id}`} className="card block no-underline">
            <span className="font-bold text-red-700">{r.blood_group}</span>{' '}
            <span className="text-gray-900">{r.units} unit(s) — {r.hospital_name || r.city}</span>{' '}
            <StatusBadge status={r.status} /> {r.is_demo && <DemoBadge />}
          </Link>
        ))}
      </div>
    </div>
  )
}
