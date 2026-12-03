// Phase 2 — Health education library (list + article reader).
import { useEffect, useState } from 'react'
import { ecoApi, EducationArticle } from '../api'
import Badge from '../components/Badge'
import EmptyState from '../components/EmptyState'
import LoadError from '../components/LoadError'
import { useLang } from '../i18n'

const CATEGORIES = [
  'diabetes', 'blood_pressure', 'heart', 'kidney', 'liver',
  'nutrition', 'maternal_child', 'preventive', 'first_aid',
]

export default function Learn() {
  const { t } = useLang()
  const [articles, setArticles] = useState<EducationArticle[]>([])
  const [open, setOpen] = useState<EducationArticle | null>(null)
  const [q, setQ] = useState('')
  const [category, setCategory] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)

  const load = () => {
    setLoading(true)
    setError('')
    const params: Record<string, string> = {}
    if (q) params.q = q
    if (category) params.category = category
    ecoApi.education(params)
      .then(setArticles)
      .catch((e) => setError(e instanceof Error ? e.message : t('phase2.common.loadFailed')))
      .finally(() => setLoading(false))
  }
  useEffect(() => { load() }, [q, category])

  const categoryLabel = (c: string) => {
    const key = `phase2.learn.category.${c}`
    const v = t(key)
    return v === key ? c : v
  }

  if (open) {
    return (
      <div>
        <button className="btn btn-outline btn-sm mb-3" onClick={() => setOpen(null)}>{t('phase2.learn.back')}</button>
        <h1 className="page-title mb-2">{open.title}</h1>
        <p className="text-sm text-gray-500 mb-3">
          {categoryLabel(open.category)} ·{' '}
          {open.reviewed ? t('phase2.learn.reviewed') : t('phase2.learn.notReviewed')}
        </p>
        {open.summary && <p className="text-gray-700 mb-3">{open.summary}</p>}
        {open.body && (
          <div className="card whitespace-pre-line text-gray-800 leading-relaxed">{open.body}</div>
        )}
        <p className="text-sm text-gray-500 mt-4">{t('phase2.learn.disclaimer')}</p>
      </div>
    )
  }

  return (
    <div>
      <h1 className="page-title mb-2">{t('phase2.learn.title')}</h1>
      <p className="text-sm text-gray-600 mb-4">{t('phase2.learn.sub')}</p>
      {error && <div className="mb-3"><LoadError message={error} onRetry={load} /></div>}

      <div className="card flex flex-col sm:flex-row gap-3 mb-4">
        <input
          className="input flex-1"
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder={t('phase2.learn.searchPlaceholder')}
          aria-label={t('phase2.learn.search')}
        />
        <select className="input" value={category} onChange={(e) => setCategory(e.target.value)} aria-label={t('phase2.learn.category')}>
          <option value="">{t('phase2.learn.allCategories')}</option>
          {CATEGORIES.map((c) => <option key={c} value={c}>{categoryLabel(c)}</option>)}
        </select>
      </div>

      {loading ? (
        <div className="space-y-2" role="status" aria-label={t('common.loading')}><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
      ) : articles.length === 0 ? (
        <EmptyState title={t('phase2.learn.empty')} />
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          {articles.map((a) => (
            <div key={a.id} className="card">
              <h2 className="font-semibold text-gray-900">{a.title}</h2>
              <p className="text-sm text-gray-600 mt-1">
                {categoryLabel(a.category)} · {a.reviewed ? t('phase2.learn.reviewed') : t('phase2.learn.notReviewed')}
              </p>
              {a.is_demo && <span className="mt-1 inline-block"><Badge tone="gray">{t('common.demoData')}</Badge></span>}
              {a.summary && <p className="text-sm text-gray-700 mt-2">{a.summary}</p>}
              <button className="btn btn-primary btn-sm mt-3" onClick={() => setOpen(a)}>
                {t('phase2.learn.read')}
              </button>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
