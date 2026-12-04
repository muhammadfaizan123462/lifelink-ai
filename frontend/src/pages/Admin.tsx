import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { adminApi, bloodApi, emergencyApi, formatDateTime, intelApi, AdminStats, Analytics, BloodRequest, EmergencyRequest } from '../api'
import { useAuth } from '../auth'
import StatCard from '../components/StatCard'
import EmptyState from '../components/EmptyState'
import { StatusBadge } from '../components/Badge'

// Admin dashboard — English-first by design (admin pages do not use t()).
// Server-side role enforcement (/admin, JWT + RBAC) is untouched; this page
// only renders what the admin endpoints return. Phase 3: the analytics
// section now shows real counts and trends from /api/intel/admin/analytics
// (requests by city, fulfilment median, monthly series, donors by group,
// appointments by status, push counts). Counts only — no personal data.

const STAT_LABELS: Record<string, string> = {
  users: 'Users',
  donors: 'Donors',
  hospitals: 'Hospitals',
  open_blood_requests: 'Open blood requests',
  posts: 'Community posts',
  open_reports: 'Open reports',
  screenings: 'Health screenings',
  marketplace_items: 'Marketplace items',
  conversations: 'Conversations',
  organ_consents: 'Organ consents',
}

const SIDEBAR = [
  { label: 'Overview', to: '/admin' },
  { label: 'Users', to: '/admin/moderation' },
  { label: 'Donors', to: '/blood/find' },
  { label: 'Hospitals', to: '/hospitals' },
  { label: 'Blood requests', to: '/blood' },
  { label: 'Organ consents', to: '/organ' },
  { label: 'Moderation', to: '/admin/moderation' },
  { label: 'Marketplace', to: '/marketplace' },
  { label: 'Campaigns', to: '/campaigns' },
  { label: 'Audit logs', to: '/admin#audit-logs' },
]

interface Verification { kind: string; id: number; name: string; status: string; city?: string | null; created_at?: string }
interface ReportRow { id: number; post_id?: number | null; reason?: string; status?: string; reporter_name?: string | null; created_at?: string }
interface TrustReportRow { id: number; target_type: string; target_id: number; target_label?: string | null; reason: string; status: string; reporter_name?: string | null; created_at?: string }
interface VerificationRequestRow { id: number; kind: string; user_name?: string | null; subject_label?: string | null; status: string; created_at?: string }
interface AdminUser { id: number; name: string; email: string; role: string; city?: string | null; is_verified?: boolean; is_suspended?: boolean; created_at?: string }
interface AuditRow { id: number; actor_id?: number | null; action: string; entity_type?: string | null; entity_id?: number | null; created_at?: string }
interface StaleRow { hospital_id: number; hospital_name: string; city?: string | null; is_verified?: boolean; last_inventory_update?: string | null }

const byNewest = <T extends { created_at?: string }>(rows: T[]) =>
  [...rows].sort((a, b) => String(b.created_at || '').localeCompare(String(a.created_at || '')))

export default function Admin() {
  const { user, loading: authLoading } = useAuth()
  const [stats, setStats] = useState<AdminStats | null>(null)
  const [verifications, setVerifications] = useState<Verification[]>([])
  const [reports, setReports] = useState<ReportRow[]>([])
  const [users, setUsers] = useState<AdminUser[]>([])
  const [audit, setAudit] = useState<AuditRow[]>([])
  const [stale, setStale] = useState<StaleRow[]>([])
  const [requests, setRequests] = useState<BloodRequest[]>([])
  const [emergencies, setEmergencies] = useState<EmergencyRequest[]>([])
  const [trustReports, setTrustReports] = useState<TrustReportRow[]>([])
  const [verificationRequests, setVerificationRequests] = useState<VerificationRequestRow[]>([])
  // Phase 3 — analytics from /api/intel/admin/analytics (counts only).
  const [analytics, setAnalytics] = useState<Analytics | null>(null)
  const [error, setError] = useState('')
  const [msg, setMsg] = useState('')
  const [loading, setLoading] = useState(true)

  const load = async () => {
    if (!user) return
    setLoading(true)
    setError('')
    const [s, v, r, u, a, inv, req, em, tr, vr, an] = await Promise.allSettled([
      adminApi.stats(),
      adminApi.verifications({}),
      adminApi.reports(),
      adminApi.users({}),
      adminApi.auditLog(),
      adminApi.inventoryMonitor(),
      bloodApi.listRequests({}),
      emergencyApi.list({}),
      adminApi.trustReports({ status: 'open' }),
      adminApi.verificationRequests({ status: 'pending' }),
      intelApi.analytics(),
    ])
    if (s.status === 'fulfilled') setStats(s.value)
    else setError(s.reason instanceof Error ? s.reason.message : 'Failed to load stats')
    if (v.status === 'fulfilled') setVerifications(v.value as Verification[])
    if (r.status === 'fulfilled') setReports(r.value as ReportRow[])
    if (u.status === 'fulfilled') setUsers(u.value as unknown as AdminUser[])
    if (a.status === 'fulfilled') setAudit(a.value as AuditRow[])
    if (inv.status === 'fulfilled') setStale(inv.value as StaleRow[])
    if (req.status === 'fulfilled') setRequests(byNewest(req.value).slice(0, 5))
    if (em.status === 'fulfilled') setEmergencies(byNewest(em.value).slice(0, 5))
    if (tr.status === 'fulfilled') setTrustReports(tr.value as TrustReportRow[])
    if (vr.status === 'fulfilled') setVerificationRequests(vr.value as VerificationRequestRow[])
    if (an.status === 'fulfilled') setAnalytics(an.value as Analytics)
    setLoading(false)
  }
  useEffect(() => { load() }, [user])

  if (authLoading) return <div className="space-y-2" role="status" aria-label="Loading"><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
  if (!user) return <p className="text-sm text-gray-600">Please <a href="/login">log in</a>.</p>
  if (!(user.role === 'admin' || user.is_admin)) return <EmptyState title="Admin only" body="This page is for administrators." />

  const entries = stats ? Object.entries(stats) : []
  const pending = verifications.filter((v) => v.status === 'pending')
  const openReports = reports.filter((r) => r.status === 'open')
  const newDonors = verifications.filter((v) => v.kind === 'donor').slice(0, 5)

  // Verification-status breakdown, derived from the verifications endpoint.
  const kinds = ['hospital', 'organization', 'donor'] as const
  const breakdown = kinds.map((kind) => {
    const rows = verifications.filter((v) => v.kind === kind)
    const count = (status: string) => rows.filter((v) => v.status === status).length
    return { kind, total: rows.length, verified: count('verified'), pending: count('pending'), rejected: count('rejected') }
  })
  const engagement = stats
    ? [
        { label: 'Community posts', value: stats.posts },
        { label: 'Conversations', value: stats.conversations },
        { label: 'Health screenings', value: stats.screenings },
        { label: 'Marketplace items', value: stats.marketplace_items },
      ]
    : []

  const decide = async (kind: string, idv: number, approve: boolean) => {
    try {
      if (approve) await adminApi.approveVerification(kind, idv)
      else await adminApi.rejectVerification(kind, idv)
      setMsg(`Verification ${approve ? 'approved' : 'rejected'}.`)
      const v = await adminApi.verifications({})
      setVerifications(v as Verification[])
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Verification decision failed')
    }
  }

  // Phase 1: trust-report resolution + verification-request decisions.
  const resolveTrustReport = async (id: number, action: string) => {
    try {
      await adminApi.resolveTrustReport(id, { action })
      setMsg(`Trust report ${action === 'action' ? 'actioned' : action === 'review' ? 'marked reviewed' : 'dismissed'}.`)
      const tr = await adminApi.trustReports({ status: 'open' })
      setTrustReports(tr as TrustReportRow[])
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Trust report resolution failed')
    }
  }
  const decideVerificationRequest = async (id: number, approve: boolean) => {
    try {
      await adminApi.decideVerificationRequest(id, { decision: approve ? 'approve' : 'reject' })
      setMsg(`Verification request ${approve ? 'approved' : 'rejected'}.`)
      const vr = await adminApi.verificationRequests({ status: 'pending' })
      setVerificationRequests(vr as VerificationRequestRow[])
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Verification decision failed')
    }
  }

  return (
    <div className="lg:flex lg:gap-6 lg:items-start">
      {/* Admin sidebar — visually separate from the public nav. */}
      <aside className="hidden lg:block w-52 shrink-0 sticky top-4" aria-label="Admin sections">
        <div className="card p-0 overflow-hidden">
          <div className="px-4 py-3 bg-gray-900 text-white text-xs font-bold uppercase tracking-wider">Admin</div>
          <nav className="py-1">
            {SIDEBAR.map((item) => (
              <Link key={item.label} to={item.to} className="block px-4 py-2 text-sm text-gray-700 hover:bg-gray-50 no-underline">
                {item.label}
              </Link>
            ))}
          </nav>
        </div>
      </aside>

      <div className="min-w-0 flex-1">
        {/* Darker header strip marks this as the admin area. */}
        <div className="rounded-xl bg-gray-900 text-white px-5 py-4 mb-6">
          <div className="text-xs font-bold uppercase tracking-widest text-red-300">Admin</div>
          <h1 className="text-2xl font-bold tracking-tight mt-1">Admin dashboard</h1>
          <p className="text-sm text-gray-300 mt-1">Key metrics, verification status and operational activity. Counts are live totals from the current database.</p>
        </div>
        {error && (
          <div className="alert alert-error mb-4" role="alert">
            <p>{error}</p>
            <button className="btn btn-outline btn-sm mt-3" onClick={load}>Try again</button>
          </div>
        )}
        {msg && <div className="alert alert-success mb-4">{msg}</div>}

        {/* Top: key metrics from adminApi.stats() — labels from the keys the API returns. */}
        <section id="overview" aria-label="Key metrics">
          <h2 className="section-title mb-3">Key metrics</h2>
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
            {loading ? (
              [0, 1, 2, 3].map((i) => (
                <div key={i} className="card" role="status" aria-label="Loading">
                  <div className="skeleton h-4 w-24 mb-2" />
                  <div className="skeleton h-9 w-16" />
                </div>
              ))
            ) : entries.length === 0 && !error ? (
              <p className="text-sm text-gray-500">No stats returned by the API.</p>
            ) : (
              entries.map(([k, v]) => (
                <StatCard key={k} label={STAT_LABELS[k] || k.replace(/_/g, ' ')} value={typeof v === 'object' ? JSON.stringify(v) : String(v)} />
              ))
            )}
          </div>
        </section>

        {/* Middle: analytics — real counts and trends from the intelligence
            API (Phase 3). Counts only, no personal data. */}
        <section aria-label="Analytics" className="mb-6">
          <h2 className="section-title mb-3">Analytics</h2>
          <p className="text-sm text-gray-500 mb-3">
            Blood requests by city, fulfilment, monthly trend, donors by blood group, appointments by status and web
            push — counts only, no personal data. The verification-status breakdown and engagement totals are below.
          </p>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-4">
            <div className="card">
              <h3 className="font-semibold mb-2">Blood requests by city</h3>
              {loading ? (
                <div className="skeleton h-16" role="status" aria-label="Loading" />
              ) : !analytics || analytics.requests_by_city.length === 0 ? (
                <p className="text-sm text-gray-500">No blood requests yet.</p>
              ) : (
                <dl className="space-y-2 text-sm">
                  {analytics.requests_by_city.map((c) => (
                    <div key={c.city} className="flex justify-between border-b border-gray-100 pb-2 last:border-0 last:pb-0">
                      <dt className="text-gray-600">{c.city}</dt>
                      <dd className="font-bold">{c.total} <span className="font-normal text-gray-500">({c.fulfilled} fulfilled)</span></dd>
                    </div>
                  ))}
                </dl>
              )}
            </div>
            <div className="card">
              <h3 className="font-semibold mb-2">Fulfilment</h3>
              {loading ? (
                <div className="skeleton h-16" role="status" aria-label="Loading" />
              ) : !analytics ? (
                <p className="text-sm text-gray-500">No analytics data.</p>
              ) : (
                <dl className="space-y-2 text-sm">
                  <div className="flex justify-between border-b border-gray-100 pb-2">
                    <dt className="text-gray-600">Requests (total)</dt>
                    <dd className="font-bold">{analytics.fulfilment.total}</dd>
                  </div>
                  <div className="flex justify-between border-b border-gray-100 pb-2">
                    <dt className="text-gray-600">Fulfilled</dt>
                    <dd className="font-bold">{analytics.fulfilment.fulfilled}</dd>
                  </div>
                  <div className="flex justify-between border-b border-gray-100 pb-2">
                    <dt className="text-gray-600">Median time to fulfil</dt>
                    <dd className="font-bold">
                      {analytics.fulfilment.median_hours != null
                        ? `${analytics.fulfilment.median_hours} h`
                        : '— (not measured yet)'}
                    </dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-gray-600">Reminders due now</dt>
                    <dd className="font-bold">{analytics.reminders_due}</dd>
                  </div>
                </dl>
              )}
            </div>
            <div className="card">
              <h3 className="font-semibold mb-2">Requests per month (last 6 months)</h3>
              {loading ? (
                <div className="skeleton h-16" role="status" aria-label="Loading" />
              ) : !analytics || analytics.monthly.length === 0 ? (
                <p className="text-sm text-gray-500">No monthly data.</p>
              ) : (
                <ul className="space-y-2 text-sm">
                  {analytics.monthly.map((m) => {
                    const max = Math.max(1, ...analytics.monthly.map((x) => x.requests))
                    return (
                      <li key={m.month}>
                        <div className="flex justify-between mb-0.5">
                          <span className="text-gray-600">{m.month}</span>
                          <span className="font-bold">{m.requests} requests · <span className="font-normal text-gray-500">{m.fulfilled} fulfilled</span></span>
                        </div>
                        <div className="h-2 bg-gray-100 rounded-full overflow-hidden" aria-hidden="true">
                          <div className="h-full bg-brand-600 rounded-full" style={{ width: `${(m.requests / max) * 100}%` }} />
                        </div>
                      </li>
                    )
                  })}
                </ul>
              )}
            </div>
            <div className="card">
              <h3 className="font-semibold mb-2">Donors by blood group</h3>
              {loading ? (
                <div className="skeleton h-16" role="status" aria-label="Loading" />
              ) : !analytics || analytics.donors_by_group.length === 0 ? (
                <p className="text-sm text-gray-500">No donors yet.</p>
              ) : (
                <dl className="space-y-2 text-sm">
                  {analytics.donors_by_group.map((d) => (
                    <div key={d.blood_group} className="flex justify-between border-b border-gray-100 pb-2 last:border-0 last:pb-0">
                      <dt className="text-gray-600 font-latin">{d.blood_group}</dt>
                      <dd className="font-bold">{d.count}</dd>
                    </div>
                  ))}
                </dl>
              )}
            </div>
            <div className="card">
              <h3 className="font-semibold mb-2">Appointments by status</h3>
              {loading ? (
                <div className="skeleton h-16" role="status" aria-label="Loading" />
              ) : !analytics || analytics.appointments_by_status.length === 0 ? (
                <p className="text-sm text-gray-500">No appointments yet.</p>
              ) : (
                <dl className="space-y-2 text-sm">
                  {analytics.appointments_by_status.map((a) => (
                    <div key={a.status} className="flex justify-between border-b border-gray-100 pb-2 last:border-0 last:pb-0">
                      <dt className="text-gray-600 capitalize">{a.status}</dt>
                      <dd className="font-bold">{a.count}</dd>
                    </div>
                  ))}
                </dl>
              )}
            </div>
            <div className="card">
              <h3 className="font-semibold mb-2">Web push</h3>
              {loading ? (
                <div className="skeleton h-16" role="status" aria-label="Loading" />
              ) : !analytics ? (
                <p className="text-sm text-gray-500">No analytics data.</p>
              ) : (
                <dl className="space-y-2 text-sm">
                  <div className="flex justify-between border-b border-gray-100 pb-2">
                    <dt className="text-gray-600">Browser subscriptions</dt>
                    <dd className="font-bold">{analytics.push.subscriptions}</dd>
                  </div>
                  <div className="flex justify-between border-b border-gray-100 pb-2">
                    <dt className="text-gray-600">Users with a subscription</dt>
                    <dd className="font-bold">{analytics.push.users_with_push}</dd>
                  </div>
                  <div className="flex justify-between">
                    <dt className="text-gray-600">Users with web push on</dt>
                    <dd className="font-bold">{analytics.push.web_push_enabled}</dd>
                  </div>
                </dl>
              )}
            </div>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="card">
              <h3 className="font-semibold mb-2">Verification status</h3>
              {loading ? (
                <div className="skeleton h-16" role="status" aria-label="Loading" />
              ) : verifications.length === 0 ? (
                <p className="text-sm text-gray-500">No verifications returned by the API.</p>
              ) : (
                <div className="space-y-2 text-sm">
                  {breakdown.map((b) => (
                    <div key={b.kind} className="flex flex-wrap gap-x-4 gap-y-1 items-center justify-between border-b border-gray-100 pb-2 last:border-0 last:pb-0">
                      <span className="font-semibold capitalize">{b.kind}s <span className="font-normal text-gray-500">({b.total})</span></span>
                      <span className="flex gap-2 flex-wrap">
                        <StatusBadge status="verified" /> {b.verified}
                        <StatusBadge status="pending" /> {b.pending}
                        <StatusBadge status="rejected" /> {b.rejected}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
            <div className="card">
              <h3 className="font-semibold mb-2">Engagement (totals)</h3>
              {loading ? (
                <div className="skeleton h-16" role="status" aria-label="Loading" />
              ) : engagement.length === 0 ? (
                <p className="text-sm text-gray-500">No engagement totals returned by the API.</p>
              ) : (
                <dl className="space-y-2 text-sm">
                  {engagement.map((e) => (
                    <div key={e.label} className="flex justify-between border-b border-gray-100 pb-2 last:border-0 last:pb-0">
                      <dt className="text-gray-600">{e.label}</dt>
                      <dd className="font-bold">{typeof e.value === 'object' ? JSON.stringify(e.value) : String(e.value)}</dd>
                    </div>
                  ))}
                </dl>
              )}
            </div>
          </div>
        </section>

        {/* Bottom: operational activity. */}
        <section aria-label="Operational activity">
          <h2 className="section-title mb-3">Operational activity</h2>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <div className="card">
              <h3 className="font-semibold mb-2">Recent blood requests</h3>
              {loading ? <div className="skeleton h-16" role="status" aria-label="Loading" /> : requests.length === 0 ? <p className="text-sm text-gray-500">No blood requests.</p> : (
                <ul className="space-y-2 text-sm">
                  {requests.map((r) => (
                    <li key={r.id}>
                      <Link to={`/blood/requests/${r.id}`} className="font-semibold text-gray-900">{r.blood_group} — {r.units} {r.units === 1 ? 'unit' : 'units'}</Link>{' '}
                      <StatusBadge status={r.status} /> <span className="text-gray-500">· {r.city}{r.created_at ? ` · ${formatDateTime(r.created_at)}` : ''}</span>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <div className="card">
              <h3 className="font-semibold mb-2">New donors</h3>
              {loading ? <div className="skeleton h-16" role="status" aria-label="Loading" /> : newDonors.length === 0 ? <p className="text-sm text-gray-500">No donor verifications.</p> : (
                <ul className="space-y-2 text-sm">
                  {newDonors.map((v) => (
                    <li key={`${v.kind}-${v.id}`} className="flex justify-between gap-2 flex-wrap">
                      <span>{v.name}{v.city ? ` · ${v.city}` : ''}</span>
                      <StatusBadge status={v.status} />
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <div className="card">
              <h3 className="font-semibold mb-2">Pending verifications — donors, hospitals &amp; organisations ({pending.length})</h3>
              {loading ? <div className="skeleton h-16" role="status" aria-label="Loading" /> : pending.length === 0 ? <p className="text-sm text-gray-500">Nothing pending verification.</p> : (
                <ul className="space-y-2 text-sm">
                  {pending.slice(0, 5).map((v) => (
                    <li key={`${v.kind}-${v.id}`} className="flex justify-between gap-2 flex-wrap items-center">
                      <span><span className="capitalize text-gray-500">{v.kind}</span> — {v.name}{v.city ? ` · ${v.city}` : ''}</span>
                      <span className="flex gap-1">
                        <button className="btn btn-outline btn-sm" onClick={() => decide(v.kind, v.id, true)}>Approve</button>
                        <button className="btn btn-outline btn-sm" onClick={() => decide(v.kind, v.id, false)}>Reject</button>
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <div className="card">
              <h3 className="font-semibold mb-2">Trust reports — open ({trustReports.length})</h3>
              {loading ? <div className="skeleton h-16" role="status" aria-label="Loading" /> : trustReports.length === 0 ? <p className="text-sm text-gray-500">No open trust reports.</p> : (
                <ul className="space-y-2 text-sm">
                  {trustReports.slice(0, 5).map((r) => (
                    <li key={r.id} className="flex justify-between gap-2 flex-wrap items-center">
                      <span>#{r.id} — {r.target_type} #{r.target_id}{r.target_label ? ` (${r.target_label})` : ''} — {r.reason}{r.reporter_name ? ` · by ${r.reporter_name}` : ''}</span>
                      <span className="flex gap-1">
                        <button className="btn btn-outline btn-sm" onClick={() => resolveTrustReport(r.id, 'dismiss')}>Dismiss</button>
                        <button className="btn btn-outline btn-sm" onClick={() => resolveTrustReport(r.id, 'review')}>Review</button>
                        <button className="btn btn-outline btn-sm" onClick={() => resolveTrustReport(r.id, 'action')}>Action</button>
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <div className="card">
              <h3 className="font-semibold mb-2">Verification requests — pending ({verificationRequests.length})</h3>
              {loading ? <div className="skeleton h-16" role="status" aria-label="Loading" /> : verificationRequests.length === 0 ? <p className="text-sm text-gray-500">No pending verification requests.</p> : (
                <ul className="space-y-2 text-sm">
                  {verificationRequests.slice(0, 5).map((r) => (
                    <li key={r.id} className="flex justify-between gap-2 flex-wrap items-center">
                      <span><span className="capitalize text-gray-500">{r.kind}</span> — {r.subject_label || r.user_name || `#${r.id}`}</span>
                      <span className="flex gap-1">
                        <button className="btn btn-outline btn-sm" onClick={() => decideVerificationRequest(r.id, true)}>Approve</button>
                        <button className="btn btn-outline btn-sm" onClick={() => decideVerificationRequest(r.id, false)}>Reject</button>
                      </span>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <div className="card">
              <h3 className="font-semibold mb-2">Moderation queue — community reports ({openReports.length})</h3>
              {loading ? <div className="skeleton h-16" role="status" aria-label="Loading" /> : openReports.length === 0 ? <p className="text-sm text-gray-500">No open reports.</p> : (
                <ul className="space-y-2 text-sm">
                  {openReports.slice(0, 5).map((r) => (
                    <li key={r.id}>Report #{r.id} — {r.reason || ''}{r.reporter_name ? ` · by ${r.reporter_name}` : ''}{r.created_at ? ` · ${formatDateTime(r.created_at)}` : ''}</li>
                  ))}
                </ul>
              )}
              <Link to="/admin/moderation" className="btn btn-outline btn-sm mt-3">Open moderation dashboard</Link>
            </div>

            <div className="card">
              <h3 className="font-semibold mb-2">Emergency requests</h3>
              {loading ? <div className="skeleton h-16" role="status" aria-label="Loading" /> : emergencies.length === 0 ? <p className="text-sm text-gray-500">No emergency requests.</p> : (
                <ul className="space-y-2 text-sm">
                  {emergencies.map((e) => (
                    <li key={e.id}>{e.emergency_type} <StatusBadge status={e.status} /> <span className="text-gray-500">{e.blood_group ? `· ${e.blood_group}` : ''}{e.created_at ? ` · ${formatDateTime(e.created_at)}` : ''}</span></li>
                  ))}
                </ul>
              )}
            </div>

            <div className="card">
              <h3 className="font-semibold mb-2">Recent users</h3>
              {loading ? <div className="skeleton h-16" role="status" aria-label="Loading" /> : users.length === 0 ? <p className="text-sm text-gray-500">No users returned by the API.</p> : (
                <ul className="space-y-2 text-sm">
                  {users.slice(0, 5).map((u) => (
                    <li key={u.id} className="flex justify-between gap-2 flex-wrap">
                      <span>{u.name} — {u.email} ({u.role})</span>
                      {u.is_suspended ? <StatusBadge status="suspended" /> : u.is_verified ? <StatusBadge status="verified" /> : <StatusBadge status="pending" />}
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <div className="card">
              <h3 className="font-semibold mb-2">Stale hospital inventory ({stale.length})</h3>
              {loading ? <div className="skeleton h-16" role="status" aria-label="Loading" /> : stale.length === 0 ? <p className="text-sm text-gray-500">All hospitals updated their inventory in the last 7 days.</p> : (
                <ul className="space-y-2 text-sm">
                  {stale.slice(0, 5).map((s) => (
                    <li key={s.hospital_id}>{s.hospital_name}{s.city ? ` · ${s.city}` : ''} <span className="text-gray-500">{s.last_inventory_update ? `· last update ${formatDateTime(s.last_inventory_update)}` : '· no inventory recorded'}</span></li>
                  ))}
                </ul>
              )}
            </div>

            <div className="card" id="audit-logs">
              <h3 className="font-semibold mb-2">Audit log</h3>
              {loading ? <div className="skeleton h-16" role="status" aria-label="Loading" /> : audit.length === 0 ? <p className="text-sm text-gray-500">No audit entries.</p> : (
                <ul className="space-y-2 text-sm">
                  {audit.slice(0, 8).map((a) => (
                    <li key={a.id}>{a.action}{a.entity_type ? ` — ${a.entity_type}${a.entity_id != null ? ` #${a.entity_id}` : ''}` : ''}<span className="text-gray-500">{a.created_at ? ` · ${formatDateTime(a.created_at)}` : ''}</span></li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        </section>
      </div>
    </div>
  )
}
