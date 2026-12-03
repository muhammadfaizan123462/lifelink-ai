import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { emergencyApi, formatDateTime, hospitalApi, EmergencyRequest, Hospital } from '../api'
import { useAuth } from '../auth'
import { StatusBadge } from '../components/Badge'
import EmptyState from '../components/EmptyState'
import LoadError from '../components/LoadError'
import { useLang } from '../i18n'

const TYPES = ['blood_needed', 'oxygen_needed', 'equipment_needed', 'transport', 'other'] as const

function typeLabelKey(type: string): string {
  switch (type) {
    case 'blood_needed': return 'emergency.type.blood'
    case 'oxygen_needed': return 'emergency.type.oxygen'
    case 'equipment_needed': return 'emergency.type.equipment'
    case 'transport': return 'emergency.type.transport'
    default: return 'emergency.type.other'
  }
}

export default function Emergency() {
  const { t } = useLang()
  const { user, loading: authLoading } = useAuth()
  const [list, setList] = useState<EmergencyRequest[]>([])
  const [loading, setLoading] = useState(true)
  const [listError, setListError] = useState('')
  const [listAuthRequired, setListAuthRequired] = useState(false)
  const [hospitals, setHospitals] = useState<Hospital[]>([])
  const [step, setStep] = useState(1)
  const [form, setForm] = useState({
    emergency_type: 'blood_needed', patient_location: '', hospital_id: '', hospital_name: '',
    blood_group: '', units: 1, supply_needed: '', contact_person: '', contact_phone: '',
    urgency: 'critical', instructions: '',
  })
  const [error, setError] = useState('')
  const [createdId, setCreatedId] = useState<number | null>(null)
  const [busy, setBusy] = useState(false)
  const set = (k: string, v: string | number) => setForm((f) => ({ ...f, [k]: v }))

  const load = () => {
    setLoading(true)
    setListError('')
    setListAuthRequired(false)
    // Open requests need sign-in (401 when signed out) — show a friendly
    // sign-in hint, not a red error box, to a signed-out visitor.
    emergencyApi.list({}).then(setList).catch((e) => {
      if ((e as Error & { status?: number }).status === 401) setListAuthRequired(true)
      else setListError(e instanceof Error ? e.message : t('common.loadError'))
    }).finally(() => setLoading(false))
    hospitalApi.list({}).then(setHospitals).catch(() => {})
  }
  useEffect(load, [])

  const validateStep = (s: number): string => {
    if (s === 1 && Number(form.units) < 1) return t('emergency.validation.units')
    if (s === 2 && !form.patient_location.trim()) return t('emergency.validation.location')
    if (s === 3 && !form.contact_person.trim()) return t('emergency.validation.contact')
    return ''
  }

  const next = () => {
    const err = validateStep(step)
    if (err) { setError(err); return }
    setError('')
    setStep((s) => Math.min(3, s + 1))
  }

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setBusy(true)
    try {
      // Validate every step before submitting from any step.
      for (const s of [1, 2, 3]) {
        const err = validateStep(s)
        if (err) { setError(err); setStep(s); return }
      }
      const hospital = hospitals.find((h) => String(h.id) === form.hospital_id)
      const created = await emergencyApi.create({
        ...form,
        units: Number(form.units),
        hospital_id: form.hospital_id ? Number(form.hospital_id) : undefined,
        hospital_name: hospital?.name || form.hospital_name || undefined,
        blood_group: form.blood_group || undefined,
        lat: 34.008,
        lng: 71.578,
      })
      setCreatedId(created.id)
      load()
    } catch (err) {
      setError(err instanceof Error ? err.message : t('common.loadError'))
    } finally {
      setBusy(false)
    }
  }

  const resetForm = () => {
    setForm({
      emergency_type: 'blood_needed', patient_location: '', hospital_id: '', hospital_name: '',
      blood_group: '', units: 1, supply_needed: '', contact_person: '', contact_phone: '',
      urgency: 'critical', instructions: '',
    })
    setStep(1)
    setCreatedId(null)
    setError('')
  }

  const setStatus = async (id: number, status: string) => {
    try {
      await emergencyApi.setStatus(id, { status })
      load()
    } catch (err) {
      setError(err instanceof Error ? err.message : t('common.loadError'))
    }
  }

  const stepTitles = [t('emergency.step1.title'), t('emergency.step2.title'), t('emergency.step3.title')]

  return (
    <div>
      <h1 className="page-title mb-4">{t('emergency.title')}</h1>
      {/* Permanent notice — always visible at the top. */}
      <div className="bg-brand-700 text-white rounded-xl p-5 mb-4" role="alert">
        <p className="font-bold">{t('common.emergencyNotice')}</p>
        <p className="text-sm text-red-100 mt-1">{t('common.emergencyNumbers')}</p>
        <p className="text-sm text-red-100 mt-1">{t('emergency.notService')}</p>
        <p className="text-sm text-red-100 mt-1">{t('emergency.formNote')}</p>
        <div className="flex gap-2 flex-wrap mt-4">
          <a className="btn btn-light btn-sm" href="tel:1122">{t('common.callRescue')}</a>
          <a className="btn btn-outline-light btn-sm" href="tel:115">{t('common.callEdhi')}</a>
        </div>
      </div>
      {error && <div className="alert alert-error mb-3">{error}</div>}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4 items-start">
        {createdId !== null ? (
          <div className="card flex flex-col gap-3">
            <h2 className="font-semibold">{t('emergency.confirm.title')}</h2>
            <p className="text-sm text-gray-700">{t('emergency.confirm.reference', { id: createdId })}</p>
            <p className="text-sm text-gray-600">{t('emergency.confirm.who')}</p>
            <p className="text-sm text-gray-600">{t('emergency.confirm.noGuarantee')}</p>
            <button className="btn btn-primary self-start" onClick={resetForm}>{t('emergency.confirm.new')}</button>
          </div>
        ) : (
          <form onSubmit={submit} className="card flex flex-col gap-3">
            <h2 className="font-semibold">{t('emergency.form.title')}</h2>
            {!authLoading && !user && <p className="alert alert-warning">{t('emergency.loginRequired')}</p>}
            {/* Progress indicator */}
            <div>
              <div className="step-dots" role="progressbar" aria-valuenow={step} aria-valuemin={1} aria-valuemax={3} aria-label={t('emergency.stepOf', { n: step })}>
                {[1, 2, 3].map((n) => (
                  <span key={n} className={`step-dot ${n < step ? 'step-dot-done' : n === step ? 'step-dot-current' : ''}`} />
                ))}
              </div>
              <p className="text-sm text-gray-500 mt-2">{t('emergency.stepOf', { n: step })} — {stepTitles[step - 1]}</p>
            </div>
            {step === 1 && (
              <>
                <div><label className="label">{t('emergency.type.label')}</label>
                  <select className="input" value={form.emergency_type} onChange={(e) => set('emergency_type', e.target.value)}>
                    {TYPES.map((ty) => <option key={ty} value={ty}>{t(typeLabelKey(ty))}</option>)}
                  </select>
                </div>
                <div className="grid grid-cols-2 gap-3">
                  <div><label className="label">{t('emergency.bloodGroup.label')}</label><input className="input" value={form.blood_group} onChange={(e) => set('blood_group', e.target.value)} placeholder="O+" /></div>
                  <div><label className="label">{t('emergency.units.label')}</label><input className="input" type="number" min={1} value={form.units} onChange={(e) => set('units', Number(e.target.value))} /></div>
                </div>
              </>
            )}
            {step === 2 && (
              <>
                <div><label className="label">{t('emergency.location.label')}</label><input className="input" required value={form.patient_location} onChange={(e) => set('patient_location', e.target.value)} placeholder={t('emergency.location.placeholder')} /></div>
                <div><label className="label">{t('emergency.hospital.label')}</label>
                  <select className="input" value={form.hospital_id} onChange={(e) => set('hospital_id', e.target.value)}>
                    <option value="">{t('common.select')}</option>
                    {hospitals.map((h) => <option key={h.id} value={h.id}>{h.name}</option>)}
                  </select>
                </div>
                <div><label className="label">{t('emergency.supply.label')}</label><input className="input" value={form.supply_needed} onChange={(e) => set('supply_needed', e.target.value)} placeholder={t('emergency.supply.placeholder')} /></div>
              </>
            )}
            {step === 3 && (
              <>
                <div><label className="label">{t('emergency.contact.label')}</label><input className="input" required value={form.contact_person} onChange={(e) => set('contact_person', e.target.value)} /></div>
                <div><label className="label">{t('emergency.phone.label')}</label><input className="input" value={form.contact_phone} onChange={(e) => set('contact_phone', e.target.value)} /></div>
                <div><label className="label">{t('emergency.notes.label')}</label><textarea className="input" value={form.instructions} onChange={(e) => set('instructions', e.target.value)} /></div>
              </>
            )}
            <div className="flex gap-2 flex-wrap">
              {step > 1 && <button type="button" className="btn btn-secondary" onClick={() => { setError(''); setStep((s) => s - 1) }}>{t('common.previous')}</button>}
              {step < 3 && <button type="button" className="btn btn-secondary" onClick={next}>{t('common.next')}</button>}
              <button type="submit" className="btn btn-primary" disabled={busy || !user}>{busy ? t('emergency.sending') : t('emergency.submit')}</button>
            </div>
          </form>
        )}
        <div>
          <h2 className="font-semibold mb-2">{t('emergency.list.title')}</h2>
          {loading ? (
            // Skeleton rows match the loaded request cards (title row + meta
            // line), so the list doesn't jump when data arrives.
            <div className="space-y-2" role="status" aria-label={t('common.loading')}>
              {[0, 1, 2].map((i) => (
                <div key={i} className="card">
                  <div className="skeleton h-5 w-2/3 mb-2" />
                  <div className="skeleton h-4 w-full" />
                </div>
              ))}
            </div>
          ) : listAuthRequired ? (
            <div className="card text-sm">
              <p className="text-gray-700">{t('emergency.list.signInToSee')}</p>
              <Link to="/login" className="btn btn-outline btn-sm mt-3">{t('nav.login')}</Link>
            </div>
          ) : listError ? (
            <LoadError message={listError} onRetry={load} />
          ) : list.length === 0 ? (
            <EmptyState title={t('emergency.list.empty')} />
          ) : (
            <div className="space-y-2">
              {list.map((r) => (
                <div key={r.id} className="card text-sm">
                  <div className="flex gap-2 flex-wrap items-center">
                    <span className="font-semibold">{t(typeLabelKey(r.emergency_type))}</span>
                    <StatusBadge status={r.status} /> <StatusBadge status={r.urgency || 'critical'} />
                  </div>
                  <p className="text-gray-500 mt-1">{r.patient_location || ''}{r.hospital_name ? ` · ${r.hospital_name}` : ''}{r.blood_group ? ` · ${r.blood_group}` : ''}{r.created_at ? ` · ${formatDateTime(r.created_at)}` : ''}</p>
                  {r.instructions && <p className="text-gray-600">{r.instructions}</p>}
                  {(user?.role === 'hospital_staff' || user?.role === 'admin' || user?.is_admin) && r.status === 'open' && (
                    <div className="flex gap-2 mt-2">
                      <button className="btn btn-outline btn-sm" onClick={() => setStatus(r.id, 'dispatched')}>{t('emergency.admin.dispatched')}</button>
                      <button className="btn btn-outline btn-sm" onClick={() => setStatus(r.id, 'resolved')}>{t('emergency.admin.resolved')}</button>
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Quick contacts + "while you wait" — fills the empty area below the
          form/list on short pages. */}
      <h2 className="section-title mt-8 mb-3">{t('emergency.quickContacts.title')}</h2>
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 mb-4">
        <div className="card">
          <div className="font-semibold text-gray-900">{t('emergency.quickContacts.rescue')}</div>
          <p className="text-sm text-gray-500 mt-1 leading-relaxed">{t('emergency.quickContacts.rescueDesc')}</p>
          <a className="btn btn-primary btn-sm mt-3" href="tel:1122">{t('emergency.quickContacts.call')}</a>
        </div>
        <div className="card">
          <div className="font-semibold text-gray-900">{t('emergency.quickContacts.edhi')}</div>
          <p className="text-sm text-gray-500 mt-1 leading-relaxed">{t('emergency.quickContacts.edhiDesc')}</p>
          <a className="btn btn-primary btn-sm mt-3" href="tel:115">{t('emergency.quickContacts.call')}</a>
        </div>
        <div className="card">
          <div className="font-semibold text-gray-900">{t('emergency.quickContacts.hospitals')}</div>
          <p className="text-sm text-gray-500 mt-1 leading-relaxed">{t('emergency.quickContacts.hospitalsDesc')}</p>
          <Link to="/hospitals" className="btn btn-secondary btn-sm mt-3">{t('emergency.quickContacts.viewHospitals')}</Link>
        </div>
      </div>
      <div className="card">
        <h3 className="font-semibold text-gray-900">{t('emergency.wait.title')}</h3>
        <p className="text-sm text-gray-600 mt-1.5 leading-relaxed">{t('emergency.wait.body')}</p>
      </div>
    </div>
  )
}
