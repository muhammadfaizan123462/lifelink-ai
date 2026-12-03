// Phase 2 — Pharmacy directory + medicine information (educational only).
import { useEffect, useState } from 'react'
import { ecoApi, Pharmacy, MedicineInfo } from '../api'
import Badge from '../components/Badge'
import EmptyState from '../components/EmptyState'
import LoadError from '../components/LoadError'
import { useLang } from '../i18n'

export default function PharmacyPage() {
  const { t } = useLang()
  const [pharmacies, setPharmacies] = useState<Pharmacy[]>([])
  const [meds, setMeds] = useState<MedicineInfo[]>([])
  const [q, setQ] = useState('')
  const [medQ, setMedQ] = useState('')
  const [only24h, setOnly24h] = useState(false)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)

  const load = () => {
    setLoading(true)
    setError('')
    const params: Record<string, string> = {}
    if (q) params.q = q
    if (only24h) params.is_24h = 'true'
    ecoApi.pharmacies(params)
      .then(setPharmacies)
      .catch((e) => setError(e instanceof Error ? e.message : t('phase2.common.loadFailed')))
      .finally(() => setLoading(false))
  }
  useEffect(() => { load() }, [q, only24h])

  useEffect(() => {
    const params: Record<string, string> = {}
    if (medQ) params.q = medQ
    ecoApi.medicines(params)
      .then(setMeds)
      .catch(() => {})
  }, [medQ])

  return (
    <div>
      <h1 className="page-title mb-2">{t('phase2.pharmacy.title')}</h1>
      <p className="text-sm text-gray-600 mb-4">{t('phase2.pharmacy.sub')}</p>
      {error && <div className="mb-3"><LoadError message={error} onRetry={load} /></div>}

      <div className="card flex flex-col sm:flex-row gap-3 mb-4">
        <input
          className="input flex-1"
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder={t('phase2.pharmacy.searchPlaceholder')}
          aria-label={t('phase2.pharmacy.search')}
        />
        <label className="flex items-center gap-2 text-sm">
          <input type="checkbox" checked={only24h} onChange={(e) => setOnly24h(e.target.checked)} />
          {t('phase2.pharmacy.open24h')}
        </label>
      </div>

      {loading ? (
        <div className="space-y-2" role="status" aria-label={t('common.loading')}><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
      ) : pharmacies.length === 0 ? (
        <EmptyState title={t('phase2.pharmacy.empty')} />
      ) : (
        <div className="space-y-2 mb-6">
          {pharmacies.map((p) => (
            <div key={p.id} className="card">
              <span className="font-semibold text-gray-900">{p.name}</span>{' '}
              {p.is_24h && <Badge tone="green">{t('phase2.pharmacy.open24h')}</Badge>}
              {p.is_verified && <Badge tone="green">{t('phase2.pharmacy.verified')}</Badge>}
              {p.is_demo && <Badge tone="gray">{t('common.demoData')}</Badge>}
              <p className="text-sm text-gray-600 mt-1">
                {[p.address, p.city, p.hours].filter(Boolean).join(' · ')}
              </p>
              {p.phone && (
                <p className="text-sm text-gray-500">
                  <a href={`tel:${p.phone.replace(/[^0-9+]/g, '')}`}>{p.phone}</a>
                </p>
              )}
              {p.services && p.services.length > 0 && (
                <p className="text-sm text-gray-500">
                  {t('phase2.pharmacy.services')}: {p.services.join(', ')}
                </p>
              )}
            </div>
          ))}
        </div>
      )}

      <h2 className="section-title mb-2">{t('phase2.medicine.title')}</h2>
      <p className="text-sm text-gray-600 mb-3">{t('phase2.medicine.sub')}</p>
      <p className="text-sm font-semibold text-amber-800 bg-amber-50 border border-amber-200 rounded-lg px-3 py-2 mb-3">
        {t('phase2.medicine.noDosage')}
      </p>
      <input
        className="input mb-3"
        value={medQ}
        onChange={(e) => setMedQ(e.target.value)}
        placeholder={t('phase2.medicine.searchPlaceholder')}
        aria-label={t('phase2.medicine.search')}
      />
      {/* Gated on loading: the unfiltered medicine list is empty until the
          fetch resolves, and the empty state must not flash first. */}
      {loading ? (
        <div className="space-y-2" role="status" aria-label={t('common.loading')}><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
      ) : meds.length === 0 ? (
        <EmptyState title={t('phase2.medicine.empty')} />
      ) : (
        <div className="space-y-2">
          {meds.map((m) => (
            <div key={m.id} className="card">
              <span className="font-semibold text-gray-900">{m.name}</span>
              {m.category && <span className="text-sm text-gray-500"> · {m.category}</span>}
              {m.is_demo && <span className="ml-2"><Badge tone="gray">{t('common.demoData')}</Badge></span>}
              <p className="text-sm text-gray-700 mt-1">
                <strong>{t('phase2.medicine.use')}:</strong> {m.use_text}
              </p>
              {m.important_notes && (
                <p className="text-sm text-gray-600">
                  <strong>{t('phase2.medicine.notes')}:</strong> {m.important_notes}
                </p>
              )}
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
