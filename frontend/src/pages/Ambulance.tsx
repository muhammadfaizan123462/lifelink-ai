// Phase 2 — Ambulance + patient-transport directory (numbers only).
import { useEffect, useState } from 'react'
import { ecoApi, AmbulanceProvider } from '../api'
import Badge from '../components/Badge'
import EmptyState from '../components/EmptyState'
import LoadError from '../components/LoadError'
import { useLang } from '../i18n'

export default function Ambulance() {
  const { t } = useLang()
  const [providers, setProviders] = useState<AmbulanceProvider[]>([])
  const [type, setType] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)

  const load = () => {
    setLoading(true)
    setError('')
    const params: Record<string, string> = {}
    if (type) params.provider_type = type
    ecoApi.ambulance(params)
      .then(setProviders)
      .catch((e) => setError(e instanceof Error ? e.message : t('phase2.common.loadFailed')))
      .finally(() => setLoading(false))
  }
  useEffect(() => { load() }, [type])

  const typeLabel = (p: string) => {
    const key = `phase2.ambulance.type.${p}`
    const v = t(key)
    return v === key ? p : v
  }

  return (
    <div>
      <h1 className="page-title mb-2">{t('phase2.ambulance.title')}</h1>
      <p className="text-sm text-gray-600 mb-3">{t('phase2.ambulance.sub')}</p>
      <p className="text-sm font-semibold text-red-800 bg-red-50 border border-red-200 rounded-lg px-3 py-2 mb-4">
        {t('phase2.ambulance.emergencyBanner')}{' '}
        <a href="tel:1122">1122</a> · <a href="tel:115">115</a>
      </p>
      {error && <div className="mb-3"><LoadError message={error} onRetry={load} /></div>}

      <div className="card flex gap-3 mb-4">
        <select className="input" value={type} onChange={(e) => setType(e.target.value)} aria-label={t('phase2.ambulance.title')}>
          <option value="">{t('common.all')}</option>
          <option value="ambulance">{t('phase2.ambulance.type.ambulance')}</option>
          <option value="wheelchair_transport">{t('phase2.ambulance.type.wheelchair_transport')}</option>
        </select>
      </div>

      {loading ? (
        <div className="space-y-2" role="status" aria-label={t('common.loading')}><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
      ) : providers.length === 0 ? (
        <EmptyState title={t('phase2.ambulance.empty')} />
      ) : (
        <div className="space-y-2">
          {providers.map((p) => (
            <div key={p.id} className="card">
              <div className="flex justify-between gap-2 flex-wrap items-start">
                <div>
                  <span className="font-semibold text-gray-900">{p.name}</span>{' '}
                  <Badge tone="gray">{typeLabel(p.provider_type)}</Badge>
                  {p.is_verified && <Badge tone="green">{t('phase2.ambulance.verified')}</Badge>}
                  {p.is_demo && <Badge tone="gray">{t('common.demoData')}</Badge>}
                  <p className="text-sm text-gray-600 mt-1">{p.city}</p>
                  {p.areas && p.areas.length > 0 && (
                    <p className="text-sm text-gray-500">
                      {t('phase2.ambulance.areas')}: {p.areas.join(', ')}
                    </p>
                  )}
                </div>
                <a className="btn btn-primary btn-sm" href={`tel:${p.phone.replace(/[^0-9+]/g, '')}`}>
                  {t('phase2.ambulance.call')} {p.phone}
                </a>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
