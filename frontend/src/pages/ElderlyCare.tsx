// Phase 2 — Elderly & disability help: step-free hospitals, caregivers,
// transport/help shortcut.
import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { ecoApi, Caregiver, Hospital, hospitalApi } from '../api'
import { useAuth } from '../auth'
import Badge from '../components/Badge'
import EmptyState from '../components/EmptyState'
import LoadError from '../components/LoadError'
import { useLang } from '../i18n'

export default function ElderlyCare() {
  const { t } = useLang()
  const { user } = useAuth()
  const [hospitals, setHospitals] = useState<Hospital[]>([])
  const [caregivers, setCaregivers] = useState<Caregiver[]>([])
  const [showForm, setShowForm] = useState(false)
  const [name, setName] = useState('')
  const [city, setCity] = useState('')
  const [skills, setSkills] = useState('')
  const [availability, setAvailability] = useState('')
  const [msg, setMsg] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)

  const load = () => {
    setLoading(true)
    setError('')
    Promise.all([
      hospitalApi.list({ wheelchair_accessible: 'true' }).then(setHospitals).catch(() => setHospitals([])),
      ecoApi.caregivers().then(setCaregivers).catch(() => setCaregivers([])),
    ])
      .catch((e) => setError(e instanceof Error ? e.message : t('phase2.common.loadFailed')))
      .finally(() => setLoading(false))
  }
  useEffect(() => { load() }, [])

  const submit = async () => {
    setMsg('')
    setError('')
    try {
      await ecoApi.createCaregiver({
        name,
        city,
        skills: skills.split(',').map((s) => s.trim()).filter(Boolean),
        availability: availability || undefined,
      })
      setMsg(t('phase2.elderly.listed'))
      setShowForm(false)
      setName('')
      setCity('')
      setSkills('')
      setAvailability('')
      load()
    } catch (err) {
      setError(err instanceof Error ? err.message : t('phase2.common.loadFailed'))
    }
  }

  return (
    <div>
      <h1 className="page-title mb-2">{t('phase2.elderly.title')}</h1>
      <p className="text-sm text-gray-600 mb-4">{t('phase2.elderly.sub')}</p>
      {msg && <div className="alert alert-success mb-3">{msg}</div>}
      {error && <div className="mb-3"><LoadError message={error} onRetry={load} /></div>}

      <h2 className="section-title mb-2">{t('phase2.elderly.accessibleTitle')}</h2>
      <p className="text-sm text-gray-600 mb-3">{t('phase2.elderly.accessibleSub')}</p>
      {loading ? (
        <div className="space-y-2" role="status" aria-label={t('common.loading')}><div className="skeleton h-16" /></div>
      ) : hospitals.length === 0 ? (
        <EmptyState title={t('phase2.elderly.accessibleEmpty')} />
      ) : (
        <div className="space-y-2 mb-6">
          {hospitals.map((h) => (
            <div key={h.id} className="card">
              <span className="font-semibold text-gray-900">{h.name}</span>{' '}
              <Badge tone="green">{t('phase2.elderly.wheelchairAccess')}</Badge>
              <p className="text-sm text-gray-600 mt-1">{h.city}</p>
              {h.services && h.services.length > 0 && (
                <p className="text-sm text-gray-500">{h.services.join(', ')}</p>
              )}
            </div>
          ))}
        </div>
      )}

      <h2 className="section-title mb-2">{t('phase2.elderly.caregiversTitle')}</h2>
      <p className="text-sm text-gray-600 mb-3">{t('phase2.elderly.caregiversSub')}</p>
      <button className="btn btn-primary mb-4" onClick={() => setShowForm(!showForm)}>
        {t('phase2.elderly.becomeCaregiver')}
      </button>
      {showForm && (
        <div className="card mb-4">
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 mb-3">
            <div>
              <label className="label">{t('phase2.elderly.name')}</label>
              <input className="input" value={name} onChange={(e) => setName(e.target.value)} />
            </div>
            <div>
              <label className="label">{t('phase2.doctors.city')}</label>
              <input className="input" value={city} onChange={(e) => setCity(e.target.value)} placeholder="Peshawar" />
            </div>
            <div>
              <label className="label">{t('phase2.elderly.skills')}</label>
              <input className="input" value={skills} onChange={(e) => setSkills(e.target.value)} placeholder={t('phase2.elderly.skillsPlaceholder')} />
            </div>
            <div>
              <label className="label">{t('phase2.elderly.availability')}</label>
              <input className="input" value={availability} onChange={(e) => setAvailability(e.target.value)} placeholder={t('phase2.elderly.availabilityPlaceholder')} />
            </div>
          </div>
          <button className="btn btn-primary" onClick={submit} disabled={!user || !name || !city}>
            {t('common.submit')}
          </button>
          {!user && <p className="text-sm text-gray-500 mt-2">{t('phase2.common.signInRequired')}</p>}
        </div>
      )}
      {/* Gated on loading: the caregiver list is empty until the fetch
          resolves, and the empty state must not flash first. */}
      {loading ? (
        <div className="space-y-2" role="status" aria-label={t('common.loading')}><div className="skeleton h-16" /></div>
      ) : caregivers.length === 0 ? (
        <EmptyState title={t('phase2.elderly.caregiversEmpty')} />
      ) : (
        <div className="space-y-2 mb-6">
          {caregivers.map((c) => (
            <div key={c.id} className="card">
              <span className="font-semibold text-gray-900">{c.name}</span>
              {c.is_verified && <span className="ml-2"><Badge tone="green">{t('phase2.doctors.verified')}</Badge></span>}
              {c.is_demo && <span className="ml-2"><Badge tone="gray">{t('common.demoData')}</Badge></span>}
              <p className="text-sm text-gray-600 mt-1">{c.city}</p>
              {c.skills && c.skills.length > 0 && (
                <p className="text-sm text-gray-500">{t('phase2.elderly.skills')}: {c.skills.join(', ')}</p>
              )}
              {c.availability && <p className="text-sm text-gray-500">{t('phase2.elderly.availability')}: {c.availability}</p>}
            </div>
          ))}
        </div>
      )}

      <div className="card">
        <h2 className="font-semibold text-gray-900 mb-1">{t('phase2.elderly.transportTitle')}</h2>
        <p className="text-sm text-gray-600 mb-3">{t('phase2.elderly.transportSub')}</p>
        <Link className="btn btn-primary btn-sm" to="/help">{t('phase2.elderly.transportLink')}</Link>
      </div>
    </div>
  )
}
