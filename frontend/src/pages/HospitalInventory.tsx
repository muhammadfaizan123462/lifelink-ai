import { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { formatDateTime, hospitalApi, InventoryItem } from '../api'
import { useAuth } from '../auth'
import EmptyState from '../components/EmptyState'
import { StatusBadge } from '../components/Badge'
import PageHeader from '../components/PageHeader'

const GROUPS = ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-']

export default function HospitalInventory() {
  const { id } = useParams()
  const { user, loading: authLoading } = useAuth()
  const [blood, setBlood] = useState<Record<string, { units: string; status: string }>>({})
  const [supplies, setSupplies] = useState<InventoryItem[]>([])
  const [msg, setMsg] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    if (!id) return
    hospitalApi.inventory(id).then((inv) => {
      if (Array.isArray(inv)) {
        const b: Record<string, { units: string; status: string }> = {}
        inv.filter((i) => i.blood_group).forEach((i) => { b[i.blood_group!] = { units: String(i.units_available ?? 0), status: i.status } })
        setBlood(b)
        setSupplies(inv.filter((i) => i.item_name))
      } else {
        const b: Record<string, { units: string; status: string }> = {}
        ;(inv.blood || []).forEach((i) => { if (i.blood_group) b[i.blood_group] = { units: String(i.units_available ?? 0), status: i.status } })
        setBlood(b)
        setSupplies(inv.supplies || [])
      }
    }).catch((e) => setError(e instanceof Error ? e.message : 'Failed to load inventory')).finally(() => setLoading(false))
  }, [id])

  const allowed = user && (user.role === 'hospital_staff' || user.role === 'admin' || user.is_admin)
  if (authLoading) return <div className="space-y-2" role="status" aria-label="Loading"><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
  if (!user) return <p className="text-sm text-gray-600">Please <a href="/login">log in</a> to update inventory.</p>
  if (!allowed) return <EmptyState title="Staff or admin only" body="Only hospital staff and admins can update inventory." />

  const saveBlood = async () => {
    if (!id) return
    setBusy(true)
    setMsg('')
    setError('')
    try {
      await hospitalApi.updateInventory(id, {
        blood: GROUPS.map((g) => ({
          blood_group: g,
          units_available: Number(blood[g]?.units || 0),
          status: blood[g]?.status || 'unconfirmed',
        })),
      })
      setMsg('Blood inventory updated — verified now.')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Update failed')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div>
      <PageHeader
        title="Update Inventory"
        sub="Only report stock you have actually verified. Anything unverified must stay “unconfirmed” — never invent stock."
      />
      {error && <div className="alert alert-error mb-3">{error}</div>}
      {msg && <div className="alert alert-success mb-3">{msg}</div>}
      <h2 className="text-lg font-bold tracking-tight mb-2">Blood groups</h2>
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 mb-4">
        {GROUPS.map((g) => (
          <div key={g} className="card">
            <div className="font-bold text-red-700">{g}</div>
            <label className="label mt-2">Units available</label>
            <input
              className="input"
              type="number"
              min={0}
              value={blood[g]?.units ?? '0'}
              onChange={(e) => setBlood((b) => ({ ...b, [g]: { units: e.target.value, status: b[g]?.status || 'unconfirmed' } }))}
            />
            <label className="label mt-2">Status</label>
            <select
              className="input"
              value={blood[g]?.status || 'unconfirmed'}
              onChange={(e) => setBlood((b) => ({ ...b, [g]: { units: b[g]?.units ?? '0', status: e.target.value } }))}
            >
              <option value="available">available</option>
              <option value="unavailable">unavailable</option>
              <option value="unconfirmed">unconfirmed</option>
            </select>
          </div>
        ))}
      </div>
      <button className="btn btn-primary mb-6" onClick={saveBlood} disabled={busy}>{busy ? 'Saving…' : 'Save blood inventory'}</button>

      <h2 className="text-lg font-bold tracking-tight mb-2">Medical supplies (current)</h2>
      {loading ? (
        <div className="space-y-2" role="status" aria-label="Loading"><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
      ) : supplies.length === 0 ? (
        <p className="text-sm text-gray-500">No supplies recorded for this hospital.</p>
      ) : (
        <div className="space-y-2">
          {supplies.map((s, i) => (
            <div key={i} className="card flex justify-between items-center gap-3 flex-wrap text-sm">
              <span className="font-semibold">{s.item_name}</span>
              <span className="text-gray-500">qty {s.quantity ?? '—'}</span>
              <StatusBadge status={s.status} />
              <span className="text-xs text-gray-500">Verified: {s.verified_at ? formatDateTime(s.verified_at) : 'not verified'}</span>
            </div>
          ))}
        </div>
      )}
      <p className="text-xs text-gray-500 mt-4">Supply updates use the same inventory endpoint; add supplies through the hospital staff dashboard flow when the API supports it.</p>
    </div>
  )
}
