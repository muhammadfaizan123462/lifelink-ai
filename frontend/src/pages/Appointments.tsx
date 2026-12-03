// Phase 2 — My appointment requests (status + cancel).
import { useEffect, useState } from 'react'
import { ecoApi, Appointment, formatDate } from '../api'
import EmptyState from '../components/EmptyState'
import LoadError from '../components/LoadError'
import { StatusBadge } from '../components/Badge'
import { useLang } from '../i18n'

export default function Appointments() {
  const { t } = useLang()
  const [appts, setAppts] = useState<Appointment[]>([])
  const [msg, setMsg] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)

  const load = () => {
    setLoading(true)
    setError('')
    ecoApi.myAppointments()
      .then(setAppts)
      .catch((e) => setError(e instanceof Error ? e.message : t('phase2.common.loadFailed')))
      .finally(() => setLoading(false))
  }
  useEffect(() => { load() }, [])

  const cancel = async (id: number) => {
    try {
      await ecoApi.cancelAppointment(id)
      setMsg(t('phase2.appt.cancelled'))
      load()
    } catch (err) {
      setError(err instanceof Error ? err.message : t('phase2.common.loadFailed'))
    }
  }

  const statusLabel = (s: string) => {
    const key = `phase2.appt.status.${s}`
    const v = t(key)
    return v === key ? s : v
  }

  return (
    <div>
      <h1 className="page-title mb-2">{t('phase2.appt.title')}</h1>
      <p className="text-sm text-gray-600 mb-4">{t('phase2.appt.sub')}</p>
      {msg && <div className="alert alert-success mb-3">{msg}</div>}
      {error && <div className="mb-3"><LoadError message={error} onRetry={load} /></div>}
      {loading ? (
        <div className="space-y-2" role="status" aria-label={t('common.loading')}><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
      ) : appts.length === 0 ? (
        <EmptyState title={t('phase2.appt.empty')} />
      ) : (
        <div className="space-y-2">
          {appts.map((a) => (
            <div key={a.id} className="card">
              <div className="flex justify-between gap-2 flex-wrap items-start">
                <div>
                  <span className="font-semibold text-gray-900">
                    {a.doctor_name || '—'}{a.doctor_specialty ? ` · ${a.doctor_specialty}` : ''}
                  </span>{' '}
                  <StatusBadge status={statusLabel(a.status)} />
                  <p className="text-sm text-gray-600 mt-1">
                    {[a.hospital_name, a.preferred_date ? formatDate(a.preferred_date) : null, a.preferred_time].filter(Boolean).join(' · ')}
                  </p>
                  {a.reason && <p className="text-sm text-gray-600">{t('phase2.appt.reason')}: {a.reason}</p>}
                  {a.note && <p className="text-sm text-gray-600">{t('phase2.appt.note')}: {a.note}</p>}
                </div>
                {(a.status === 'pending' || a.status === 'confirmed') && (
                  <button className="btn btn-outline btn-sm" onClick={() => cancel(a.id)}>
                    {t('phase2.appt.cancel')}
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
