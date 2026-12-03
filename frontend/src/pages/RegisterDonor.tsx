import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { bloodApi } from '../api'
import { BloodDisclaimer } from '../components/BloodDisclaimer'
import EligibilityChecklist from '../components/EligibilityChecklist'
import { useAuth } from '../auth'
import { useLang } from '../i18n'

const GROUPS = ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-']

export default function RegisterDonor() {
  const { t } = useLang()
  const { user, loading: authLoading } = useAuth()
  const navigate = useNavigate()
  const [form, setForm] = useState({
    full_name: user?.name || '',
    blood_group: 'O+',
    city: user?.city || 'Peshawar',
    lat: '34.0080',
    lng: '71.5780',
    contact_preference: 'app',
    availability_status: 'available',
    last_donation_date: '',
    consent_to_requests: true,
  })
  const [error, setError] = useState('')
  const [done, setDone] = useState('')
  const [busy, setBusy] = useState(false)
  const set = (k: string, v: string | boolean) => setForm((f) => ({ ...f, [k]: v }))

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setBusy(true)
    try {
      await bloodApi.registerDonor({
        ...form,
        lat: parseFloat(form.lat) || undefined,
        lng: parseFloat(form.lng) || undefined,
        last_donation_date: form.last_donation_date || undefined,
      })
      setDone(t('blood.register.done'))
      setTimeout(() => navigate('/blood'), 1200)
    } catch (err) {
      setError(err instanceof Error ? err.message : t('common.loadError'))
    } finally {
      setBusy(false)
    }
  }

  if (authLoading) return <div className="space-y-2" role="status" aria-label={t('common.loading')}><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
  if (!user) return <p className="text-sm text-gray-600">{t('blood.register.loginBefore')} <a href="/login">{t('blood.register.loginLink')}</a> {t('blood.register.loginAfter')}</p>

  return (
    <div className="max-w-lg mx-auto">
      <h1 className="page-title mb-4">{t('blood.register.title')}</h1>
      <BloodDisclaimer />
      <div className="mb-4"><EligibilityChecklist /></div>
      <form onSubmit={submit} className="card flex flex-col gap-3">
        {error && <div className="alert alert-error">{error}</div>}
        {done && <div className="alert alert-success">{done}</div>}
        <div><label className="label">{t('blood.register.fullName')}</label><input className="input" required value={form.full_name} onChange={(e) => set('full_name', e.target.value)} /></div>
        <div><label className="label">{t('blood.register.bloodGroup')}</label>
          <select className="input" value={form.blood_group} onChange={(e) => set('blood_group', e.target.value)}>
            {GROUPS.map((g) => <option key={g} value={g}>{g}</option>)}
          </select>
        </div>
        <div><label className="label">{t('blood.register.city')}</label><input className="input" required value={form.city} onChange={(e) => set('city', e.target.value)} /></div>
        <div className="grid grid-cols-2 gap-3">
          <div><label className="label">{t('blood.register.latitude')}</label><input className="input" value={form.lat} onChange={(e) => set('lat', e.target.value)} /></div>
          <div><label className="label">{t('blood.register.longitude')}</label><input className="input" value={form.lng} onChange={(e) => set('lng', e.target.value)} /></div>
        </div>
        <div><label className="label">{t('blood.register.contactPref')}</label>
          <select className="input" value={form.contact_preference} onChange={(e) => set('contact_preference', e.target.value)}>
            <option value="app">{t('blood.register.prefApp')}</option>
            <option value="phone">{t('blood.register.prefPhone')}</option>
            <option value="email">{t('blood.register.prefEmail')}</option>
          </select>
          <p className="text-xs text-gray-500 mt-1">{t('blood.register.prefNote')}</p>
        </div>
        <div><label className="label">{t('blood.register.availability')}</label>
          <select className="input" value={form.availability_status} onChange={(e) => set('availability_status', e.target.value)}>
            <option value="available">{t('blood.register.available')}</option>
            <option value="unavailable">{t('blood.register.unavailable')}</option>
          </select>
        </div>
        <div><label className="label">{t('blood.register.lastDonation')}</label><input className="input" type="date" value={form.last_donation_date} onChange={(e) => set('last_donation_date', e.target.value)} /></div>
        <label className="text-sm flex gap-2 items-center">
          <input type="checkbox" checked={form.consent_to_requests} onChange={(e) => set('consent_to_requests', e.target.checked)} />
          {t('blood.register.consent')}
        </label>
        <button className="btn btn-primary" disabled={busy}>{busy ? t('blood.register.saving') : t('blood.register.save')}</button>
      </form>
    </div>
  )
}
