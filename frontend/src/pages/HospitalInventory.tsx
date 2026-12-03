import { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { formatDateTime, hospitalApi, InventoryItem } from '../api'
import { useAuth } from '../auth'
import { useLang } from '../i18n'
import EmptyState from '../components/EmptyState'
import { StatusBadge } from '../components/Badge'
import PageHeader from '../components/PageHeader'

const GROUPS = ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-']

export default function HospitalInventory() {
  const { id } = useParams()
  const { user, loading: authLoading } = useAuth()
  const { t } = useLang()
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
  if (authLoading) return <div className="space-y-2" role="status" aria-label={t('hospitals.inventory.loading')}><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
  if (!user) return <p className="text-sm text-gray-600">{t('hospitals.inventory.loginBefore')} <a href="/login">{t('hospitals.inventory.loginLink')}</a> {t('hospitals.inventory.loginAfter')}</p>
  if (!allowed) return <EmptyState title={t('hospitals.inventory.staffOnlyTitle')} body={t('hospitals.inventory.staffOnlyBody')} />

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
      setMsg(t('hospitals.inventory.saved'))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Update failed')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div>
      <PageHeader
        title={t('hospitals.inventory.title')}
        sub={t('hospitals.inventory.sub')}
      />
      {error && <div className="alert alert-error mb-3">{error}</div>}
      {msg && <div className="alert alert-success mb-3">{msg}</div>}
      <h2 className="text-lg font-bold tracking-tight mb-2">{t('hospitals.inventory.bloodGroups')}</h2>
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 mb-4">
        {GROUPS.map((g) => (
          <div key={g} className="card">
            <div className="font-bold text-red-700">{g}</div>
            <label className="label mt-2">{t('hospitals.inventory.units')}</label>
            <input
              className="input"
              type="number"
              min={0}
              value={blood[g]?.units ?? '0'}
              onChange={(e) => setBlood((b) => ({ ...b, [g]: { units: e.target.value, status: b[g]?.status || 'unconfirmed' } }))}
            />
            <label className="label mt-2">{t('hospitals.inventory.status')}</label>
            <select
              className="input"
              value={blood[g]?.status || 'unconfirmed'}
              onChange={(e) => setBlood((b) => ({ ...b, [g]: { units: b[g]?.units ?? '0', status: e.target.value } }))}
            >
              <option value="available">{t('hospitals.inventory.statusAvailable')}</option>
              <option value="unavailable">{t('hospitals.inventory.statusUnavailable')}</option>
              <option value="unconfirmed">{t('hospitals.inventory.statusUnconfirmed')}</option>
            </select>
          </div>
        ))}
      </div>
      <button className="btn btn-primary mb-6" onClick={saveBlood} disabled={busy}>{busy ? t('hospitals.inventory.saving') : t('hospitals.inventory.save')}</button>

      <h2 className="text-lg font-bold tracking-tight mb-2">{t('hospitals.inventory.suppliesHeading')}</h2>
      {loading ? (
        <div className="space-y-2" role="status" aria-label={t('hospitals.inventory.loading')}><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
      ) : supplies.length === 0 ? (
        <p className="text-sm text-gray-500">{t('hospitals.inventory.noSupplies')}</p>
      ) : (
        <div className="space-y-2">
          {supplies.map((s, i) => (
            <div key={i} className="card flex justify-between items-center gap-3 flex-wrap text-sm">
              <span className="font-semibold">{s.item_name}</span>
              <span className="text-gray-500">qty {s.quantity ?? '—'}</span>
              <StatusBadge status={s.status} />
              <span className="text-xs text-gray-500">{t('hospitals.inventory.verified')}: {s.verified_at ? formatDateTime(s.verified_at) : t('hospitals.inventory.notVerified')}</span>
            </div>
          ))}
        </div>
      )}
      <p className="text-xs text-gray-500 mt-4">{t('hospitals.inventory.suppliesNote')}</p>
    </div>
  )
}
