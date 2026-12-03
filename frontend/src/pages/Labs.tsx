// Phase 2 — Diagnostic lab directory (test search, home sampling).
import { useEffect, useState } from 'react'
import { ecoApi, Lab } from '../api'
import Badge from '../components/Badge'
import EmptyState from '../components/EmptyState'
import LoadError from '../components/LoadError'
import { useLang } from '../i18n'

export default function Labs() {
  const { t } = useLang()
  const [labs, setLabs] = useState<Lab[]>([])
  const [test, setTest] = useState('')
  const [homeSampling, setHomeSampling] = useState(false)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)

  const load = () => {
    setLoading(true)
    setError('')
    const params: Record<string, string> = {}
    if (test) params.test = test
    if (homeSampling) params.home_sampling = 'true'
    ecoApi.labs(params)
      .then(setLabs)
      .catch((e) => setError(e instanceof Error ? e.message : t('phase2.common.loadFailed')))
      .finally(() => setLoading(false))
  }
  useEffect(() => { load() }, [test, homeSampling])

  return (
    <div>
      <h1 className="page-title mb-2">{t('phase2.labs.title')}</h1>
      <p className="text-sm text-gray-600 mb-4">{t('phase2.labs.sub')}</p>
      {error && <div className="mb-3"><LoadError message={error} onRetry={load} /></div>}

      <div className="card flex flex-col sm:flex-row gap-3 mb-4">
        <input
          className="input flex-1"
          value={test}
          onChange={(e) => setTest(e.target.value)}
          placeholder={t('phase2.labs.testPlaceholder')}
          aria-label={t('phase2.labs.testSearch')}
        />
        <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" checked={homeSampling} onChange={(e) => setHomeSampling(e.target.checked)} />
          {t('phase2.labs.homeSampling')}
        </label>
      </div>

      {loading ? (
        <div className="space-y-2" role="status" aria-label={t('common.loading')}><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
      ) : labs.length === 0 ? (
        <EmptyState title={t('phase2.labs.empty')} />
      ) : (
        <div className="space-y-2">
          {labs.map((l) => (
            <div key={l.id} className="card">
              <span className="font-semibold text-gray-900">{l.name}</span>{' '}
              {l.home_sampling && <Badge tone="green">{t('phase2.labs.homeSampling')}</Badge>}
              {l.is_verified && <Badge tone="green">{t('phase2.labs.verified')}</Badge>}
              {l.is_demo && <Badge tone="gray">{t('common.demoData')}</Badge>}
              <p className="text-sm text-gray-600 mt-1">
                {[l.address, l.city, l.hours].filter(Boolean).join(' · ')}
              </p>
              {l.phone && (
                <p className="text-sm text-gray-500">
                  <a href={`tel:${l.phone.replace(/[^0-9+]/g, '')}`}>{l.phone}</a>
                </p>
              )}
              {l.tests && l.tests.length > 0 && (
                <p className="text-sm text-gray-500">
                  {t('phase2.labs.tests')}: {l.tests.join(', ')}
                </p>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
