import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { marketplaceApi } from '../api'
import { useAuth } from '../auth'
import { useLang } from '../i18n'

export default function MarketplaceNew() {
  const { user, loading: authLoading } = useAuth()
  const { t } = useLang()
  const navigate = useNavigate()
  const [form, setForm] = useState({ title: '', category: 'wheelchair', description: '', condition: 'good', city: 'Peshawar' })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const set = (k: string, v: string) => setForm((f) => ({ ...f, [k]: v }))

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      const item = await marketplaceApi.createItem({ ...form, status: 'available' })
      navigate(`/marketplace/${item.id}`)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to list item')
    } finally {
      setBusy(false)
    }
  }

  if (authLoading) return <div className="space-y-2" role="status" aria-label={t('marketplace.new.loading')}><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
  if (!user) return <p className="text-sm text-gray-600">{t('marketplace.new.loginBefore')} <a href="/login">{t('marketplace.new.loginLink')}</a> {t('marketplace.new.loginAfter')}</p>

  return (
    <div className="max-w-lg mx-auto">
      <h1 className="page-title mb-4">{t('marketplace.new.title')}</h1>
      <form onSubmit={submit} className="card flex flex-col gap-3">
        {error && <div className="alert alert-error">{error}</div>}
        <div><label className="label">{t('marketplace.new.titleLabel')}</label><input className="input" required placeholder={t('marketplace.new.titlePlaceholder')} value={form.title} onChange={(e) => set('title', e.target.value)} /></div>
        <div><label className="label">{t('marketplace.new.category')}</label>
          <select className="input" value={form.category} onChange={(e) => set('category', e.target.value)}>
            <option value="wheelchair">{t('marketplace.new.categoryWheelchair')}</option>
            <option value="oxygen">{t('marketplace.new.categoryOxygen')}</option>
            <option value="crutches">{t('marketplace.new.categoryCrutches')}</option>
            <option value="hospital_bed">{t('marketplace.new.categoryHospitalBed')}</option>
            <option value="other">{t('marketplace.new.categoryOther')}</option>
          </select>
        </div>
        <div><label className="label">{t('marketplace.new.description')}</label><textarea className="input" rows={3} value={form.description} onChange={(e) => set('description', e.target.value)} /></div>
        <div><label className="label">{t('marketplace.new.condition')}</label>
          <select className="input" value={form.condition} onChange={(e) => set('condition', e.target.value)}>
            <option value="new">{t('marketplace.new.conditionNew')}</option><option value="good">{t('marketplace.new.conditionGood')}</option><option value="used">{t('marketplace.new.conditionUsed')}</option>
          </select>
        </div>
        <div><label className="label">{t('marketplace.new.city')}</label><input className="input" value={form.city} onChange={(e) => set('city', e.target.value)} /></div>
        <button className="btn btn-primary" disabled={busy}>{busy ? t('marketplace.new.listing') : t('marketplace.new.listItem')}</button>
      </form>
    </div>
  )
}
