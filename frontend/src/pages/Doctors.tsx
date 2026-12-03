// Phase 2 — Doctor directory + appointment request form.
import { useEffect, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { ecoApi, Doctor } from '../api'
import { useAuth } from '../auth'
import Badge, { StatusBadge } from '../components/Badge'
import EmptyState from '../components/EmptyState'
import LoadError from '../components/LoadError'
import { useLang } from '../i18n'

const SPECIALTIES = [
  'Cardiology', 'Paediatrics', 'Gynaecology', 'Medicine', 'Surgery',
  'Nephrology', 'Orthopaedics', 'Dermatology', 'Ophthalmology', 'ENT',
  'Psychiatry', 'Dentistry',
]

export default function Doctors() {
  const { t } = useLang()
  const { user } = useAuth()
  const [searchParams] = useSearchParams()
  const [doctors, setDoctors] = useState<Doctor[]>([])
  const [specialty, setSpecialty] = useState(searchParams.get('specialty') || '')
  const [city, setCity] = useState('')
  const [selected, setSelected] = useState<Doctor | null>(null)
  const [date, setDate] = useState('')
  const [time, setTime] = useState('')
  const [reason, setReason] = useState('')
  const [msg, setMsg] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)

  const load = () => {
    setLoading(true)
    setError('')
    const params: Record<string, string> = {}
    if (specialty) params.specialty = specialty
    if (city) params.city = city
    ecoApi.doctors(params)
      .then(setDoctors)
      .catch((e) => setError(e instanceof Error ? e.message : t('phase2.common.loadFailed')))
      .finally(() => setLoading(false))
  }
  useEffect(() => { load() }, [specialty, city])

  const request = async () => {
    if (!selected) return
    setMsg('')
    setError('')
    try {
      await ecoApi.requestAppointment({
        doctor_id: selected.id,
        preferred_date: date || undefined,
        preferred_time: time || undefined,
        reason: reason || undefined,
      })
      setMsg(t('phase2.doctors.requested'))
      setSelected(null)
      setDate('')
      setTime('')
      setReason('')
    } catch (err) {
      setError(err instanceof Error ? err.message : t('phase2.common.loadFailed'))
    }
  }

  return (
    <div>
      <h1 className="page-title mb-2">{t('phase2.doctors.title')}</h1>
      <p className="text-sm text-gray-600 mb-4">{t('phase2.doctors.sub')}</p>
      {msg && <div className="alert alert-success mb-3">{msg}</div>}
      {error && <div className="mb-3"><LoadError message={error} onRetry={load} /></div>}

      <div className="card flex flex-col sm:flex-row gap-3 mb-4">
        <div className="flex-1">
          <label className="label">{t('phase2.doctors.specialty')}</label>
          <select className="input" value={specialty} onChange={(e) => setSpecialty(e.target.value)}>
            <option value="">{t('phase2.doctors.allSpecialties')}</option>
            {SPECIALTIES.map((s) => <option key={s} value={s}>{s}</option>)}
          </select>
        </div>
        <div className="flex-1">
          <label className="label">{t('phase2.doctors.city')}</label>
          <input className="input" value={city} onChange={(e) => setCity(e.target.value)} placeholder="Peshawar" />
        </div>
      </div>

      {loading ? (
        <div className="space-y-2" role="status" aria-label={t('common.loading')}><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
      ) : doctors.length === 0 ? (
        <EmptyState title={t('phase2.doctors.empty')} />
      ) : (
        <div className="space-y-2 mb-4">
          {doctors.map((d) => (
            <div key={d.id} className="card">
              <div className="flex justify-between gap-2 flex-wrap items-start">
                <div>
                  <span className="font-semibold text-lg text-gray-900">{d.name}</span>{' '}
                  <StatusBadge status={d.specialty} />
                  {d.is_verified ? (
                    <Badge tone="green">{t('phase2.doctors.verified')}</Badge>
                  ) : (
                    <Badge tone="gray">{t('phase2.doctors.notVerified')}</Badge>
                  )}
                  {d.is_demo && <Badge tone="gray">{t('common.demoData')}</Badge>}
                  <p className="text-sm text-gray-600 mt-1">
                    {[d.qualifications, d.hospital_name, d.city].filter(Boolean).join(' · ')}
                  </p>
                  <p className="text-sm text-gray-500">
                    {d.days ? `${t('phase2.doctors.days')}: ${d.days}` : ''}
                    {d.hours ? ` · ${t('phase2.doctors.hours')}: ${d.hours}` : ''}
                  </p>
                  {d.phone && (
                    <p className="text-sm text-gray-500">
                      {t('phase2.doctors.phone')}: <a href={`tel:${d.phone.replace(/[^0-9+]/g, '')}`}>{d.phone}</a>
                    </p>
                  )}
                </div>
                <button
                  className="btn btn-primary btn-sm"
                  onClick={() => { setSelected(d); setMsg(''); }}
                >
                  {t('phase2.doctors.requestTitle')}
                </button>
              </div>
            </div>
          ))}
        </div>
      )}

      {selected && (
        <div className="card">
          <h2 className="font-semibold mb-1">{t('phase2.doctors.requestTitle')} — {selected.name}</h2>
          <p className="text-sm text-gray-500 mb-3">{t('phase2.doctors.requestSub')}</p>
          {!user && <p className="text-sm text-gray-500 mb-3">{t('phase2.doctors.signInToRequest')}</p>}
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 mb-3">
            <div>
              <label className="label">{t('phase2.doctors.date')}</label>
              <input type="date" className="input" value={date} onChange={(e) => setDate(e.target.value)} />
            </div>
            <div>
              <label className="label">{t('phase2.doctors.time')}</label>
              <input className="input" value={time} onChange={(e) => setTime(e.target.value)} placeholder={t('phase2.doctors.timePlaceholder')} />
            </div>
          </div>
          <div className="mb-3">
            <label className="label">{t('phase2.doctors.reason')}</label>
            <input className="input" value={reason} onChange={(e) => setReason(e.target.value)} placeholder={t('phase2.doctors.reasonPlaceholder')} />
          </div>
          <div className="flex gap-2">
            <button className="btn btn-primary" onClick={request} disabled={!user}>{t('phase2.doctors.submit')}</button>
            <button className="btn btn-outline" onClick={() => setSelected(null)}>{t('common.cancel')}</button>
          </div>
          <p className="text-sm mt-3">
            <Link to="/appointments">{t('phase2.services.appointments')}</Link>
          </p>
        </div>
      )}
    </div>
  )
}
