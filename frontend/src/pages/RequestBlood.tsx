import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { bloodApi, hospitalApi, Hospital } from '../api'
import { BloodDisclaimer } from '../components/BloodDisclaimer'
import { useAuth } from '../auth'
import { useLang } from '../i18n'

const GROUPS = ['A+', 'A-', 'B+', 'B-', 'AB+', 'AB-', 'O+', 'O-']

export default function RequestBlood() {
  const { t } = useLang()
  const { user, loading: authLoading } = useAuth()
  const navigate = useNavigate()
  const [hospitals, setHospitals] = useState<Hospital[]>([])
  const [form, setForm] = useState({
    patient_ref: '', blood_group: 'O+', units: 2, hospital_id: '', hospital_name: '',
    department: '', city: 'Peshawar', required_at: '', urgency: 'high',
    contact_person: user?.name || '', contact_phone: '',
  })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const set = (k: string, v: string | number) => setForm((f) => ({ ...f, [k]: v }))

  useEffect(() => {
    hospitalApi.list({}).then(setHospitals).catch(() => {})
  }, [])

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setBusy(true)
    try {
      const hospital = hospitals.find((h) => String(h.id) === form.hospital_id)
      const req = await bloodApi.createRequest({
        ...form,
        units: Number(form.units),
        hospital_id: form.hospital_id ? Number(form.hospital_id) : undefined,
        hospital_name: hospital?.name || form.hospital_name || undefined,
        required_at: form.required_at ? new Date(form.required_at).toISOString() : undefined,
      })
      navigate(`/blood/requests/${req.id}`)
    } catch (err) {
      setError(err instanceof Error ? err.message : t('common.loadError'))
    } finally {
      setBusy(false)
    }
  }

  if (authLoading) return <div className="space-y-2" role="status" aria-label={t('common.loading')}><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
  if (!user) return <p className="text-sm text-gray-600">{t('blood.request.loginBefore')} <a href="/login">{t('blood.request.loginLink')}</a> {t('blood.request.loginAfter')}</p>

  return (
    <div className="max-w-lg mx-auto">
      <h1 className="page-title mb-4">{t('blood.request.title')}</h1>
      <BloodDisclaimer />
      <form onSubmit={submit} className="card flex flex-col gap-3">
        {error && <div className="alert alert-error">{error}</div>}
        <div><label className="label">{t('blood.request.patientRef')}</label><input className="input" required placeholder={t('blood.request.patientRefPlaceholder')} value={form.patient_ref} onChange={(e) => set('patient_ref', e.target.value)} /></div>
        <div className="grid grid-cols-2 gap-3">
          <div><label className="label">{t('blood.request.bloodGroup')}</label>
            <select className="input" value={form.blood_group} onChange={(e) => set('blood_group', e.target.value)}>
              {GROUPS.map((g) => <option key={g} value={g}>{g}</option>)}
            </select>
          </div>
          <div><label className="label">{t('blood.request.units')}</label><input className="input" type="number" min={1} value={form.units} onChange={(e) => set('units', Number(e.target.value))} /></div>
        </div>
        <div><label className="label">{t('blood.request.hospital')}</label>
          <select className="input" value={form.hospital_id} onChange={(e) => set('hospital_id', e.target.value)}>
            <option value="">{t('blood.request.hospitalSelect')}</option>
            {hospitals.map((h) => <option key={h.id} value={h.id}>{h.name} — {h.city}</option>)}
          </select>
        </div>
        <div><label className="label">{t('blood.request.department')}</label><input className="input" value={form.department} onChange={(e) => set('department', e.target.value)} placeholder={t('blood.request.departmentPlaceholder')} /></div>
        <div><label className="label">{t('blood.request.city')}</label><input className="input" value={form.city} onChange={(e) => set('city', e.target.value)} /></div>
        <div><label className="label">{t('blood.request.requiredBy')}</label><input className="input" type="datetime-local" value={form.required_at} onChange={(e) => set('required_at', e.target.value)} /></div>
        <div><label className="label">{t('blood.request.urgency')}</label>
          <select className="input" value={form.urgency} onChange={(e) => set('urgency', e.target.value)}>
            <option value="low">{t('blood.urgency.low')}</option><option value="medium">{t('blood.urgency.medium')}</option><option value="high">{t('blood.urgency.high')}</option><option value="critical">{t('blood.urgency.critical')}</option>
          </select>
        </div>
        <div><label className="label">{t('blood.request.contactPerson')}</label><input className="input" required value={form.contact_person} onChange={(e) => set('contact_person', e.target.value)} /></div>
        <div><label className="label">{t('blood.request.contactPhone')}</label><input className="input" value={form.contact_phone} onChange={(e) => set('contact_phone', e.target.value)} /></div>
        <button className="btn btn-primary" disabled={busy}>{busy ? t('blood.request.creating') : t('blood.request.create')}</button>
      </form>
    </div>
  )
}
