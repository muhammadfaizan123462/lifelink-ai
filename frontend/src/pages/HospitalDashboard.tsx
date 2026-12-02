import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { hospitalApi, plural, Hospital, BloodRequest } from '../api'
import { useAuth } from '../auth'
import EmptyState from '../components/EmptyState'
import { StatusBadge } from '../components/Badge'
import PageHeader from '../components/PageHeader'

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
  if (authLoading) return <div className="space-y-2" role="status" aria-label="Loading"><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
  if (!user) return <p className="text-sm text-gray-600">Please <a href="/login">log in</a> to view the staff dashboard.</p>
  if (!allowed) return <EmptyState title="Staff or admin only" body="This dashboard is for hospital staff and admins." />
  if (error && !h) return <div className="alert alert-error">{error}</div>
  if (!h) return <div className="card" role="status" aria-label="Loading"><div className="skeleton h-6 w-1/2 mb-3" /><div className="skeleton h-4 w-full mb-2" /><div className="skeleton h-4 w-3/4" /></div>

  return (
    <div>
      <PageHeader
        title={`${h.name} — Staff Dashboard`}
        sub="Manage this hospital's profile, inventory, staff, and blood requests."
        actions={
          <>
            <Link to={`/hospitals/${h.id}/inventory`} className="btn btn-primary">Update inventory</Link>
            <Link to={`/hospitals/${h.id}`} className="btn btn-secondary">Public page</Link>
          </>
        }
      />
      <h2 className="text-lg font-bold tracking-tight mb-2">Blood requests naming this hospital</h2>
      {loadingRequests ? (
        <div className="space-y-2" role="status" aria-label="Loading"><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
      ) : requests.length === 0 ? (
        <EmptyState title="No requests" body="Blood requests that name this hospital will appear here." />
      ) : (
        <div className="space-y-2 mb-4">
          {requests.map((r) => (
            <Link key={r.id} to={`/blood/requests/${r.id}`} className="card card-link block no-underline text-sm">
              <span className="font-bold text-red-700">{r.blood_group}</span> {plural(r.units, 'unit')} — <StatusBadge status={r.status} /> <StatusBadge status={r.urgency} />
            </Link>
          ))}
        </div>
      )}
      <h2 className="text-lg font-bold tracking-tight mb-2">Staff{loadingStaff ? '' : ` (${staff.length})`}</h2>
      <div className="card">
        {loadingStaff ? (
          <div className="space-y-2" role="status" aria-label="Loading"><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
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
