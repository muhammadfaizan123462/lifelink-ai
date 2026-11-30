import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { hospitalApi, plural, Hospital, BloodRequest } from '../api'
import { useAuth } from '../auth'
import EmptyState from '../components/EmptyState'
import { StatusBadge } from '../components/Badge'

export default function HospitalDashboard() {
  const { id } = useParams()
  const { user, loading: authLoading } = useAuth()
  const [h, setH] = useState<Hospital | null>(null)
  const [staff, setStaff] = useState<{ id: number; user_id: number; user_name?: string | null; role_in_hospital?: string | null; is_authorized?: boolean }[]>([])
  const [requests, setRequests] = useState<BloodRequest[]>([])
  const [error, setError] = useState('')
  const [loadingRequests, setLoadingRequests] = useState(true)
  const [loadingStaff, setLoadingStaff] = useState(true)

  useEffect(() => {
    if (!id) return
    hospitalApi.get(id).then(setH).catch((e) => setError(e instanceof Error ? e.message : 'Failed to load'))
    hospitalApi.staff(id).then(setStaff).catch(() => {}).finally(() => setLoadingStaff(false))
    hospitalApi.requests(id).then(setRequests).catch(() => {}).finally(() => setLoadingRequests(false))
  }, [id])

  const allowed = user && (user.role === 'hospital_staff' || user.role === 'admin' || user.is_admin)
  if (authLoading) return <p className="text-sm text-gray-500">Loading…</p>
  if (!user) return <p className="text-sm text-gray-600">Please <a href="/login">log in</a> to view the staff dashboard.</p>
  if (!allowed) return <EmptyState title="Staff or admin only" body="This dashboard is for hospital staff and admins." />
  if (error && !h) return <div className="bg-red-50 text-red-700 text-sm p-3 rounded">{error}</div>
  if (!h) return <p className="text-gray-500">Loading…</p>

  return (
    <div>
      <h1 className="text-2xl font-bold mb-1">{h.name} — Staff Dashboard</h1>
      <p className="text-gray-500 mb-4">Manage this hospital's profile, inventory, staff, and blood requests.</p>
      <div className="flex gap-2 flex-wrap mb-4">
        <Link to={`/hospitals/${h.id}/inventory`} className="btn btn-primary">Update inventory</Link>
        <Link to={`/hospitals/${h.id}`} className="btn btn-outline">Public page</Link>
      </div>
      <h2 className="text-lg font-bold mb-2">Blood requests naming this hospital</h2>
      {loadingRequests ? (
        <p className="text-sm text-gray-500">Loading...</p>
      ) : requests.length === 0 ? (
        <EmptyState title="No requests" body="Blood requests that name this hospital will appear here." />
      ) : (
        <div className="space-y-2 mb-4">
          {requests.map((r) => (
            <Link key={r.id} to={`/blood/requests/${r.id}`} className="card block no-underline text-sm">
              <span className="font-bold text-red-700">{r.blood_group}</span> {plural(r.units, 'unit')} — <StatusBadge status={r.status} /> <StatusBadge status={r.urgency} />
            </Link>
          ))}
        </div>
      )}
      <h2 className="text-lg font-bold mb-2">Staff{loadingStaff ? '' : ` (${staff.length})`}</h2>
      <div className="card">
        {loadingStaff ? (
          <p className="text-sm text-gray-500">Loading...</p>
        ) : staff.length === 0 ? (
          <p className="text-sm text-gray-500">No staff records returned by the API.</p>
        ) : (
          <ul className="space-y-2">
            {staff.map((s) => (
              <li key={s.id} className="text-sm flex items-center justify-between gap-2">
                <span className="font-medium">{s.user_name ?? `User #${s.user_id}`}</span>
                <span className="text-gray-500">{s.role_in_hospital ?? 'Staff'}{s.is_authorized ? '' : ' · not authorized'}</span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  )
}
