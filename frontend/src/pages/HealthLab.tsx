import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { healthLabApi, type Screener } from '../api'
import EmptyState from '../components/EmptyState'
import LoadError from '../components/LoadError'
import PageHeader from '../components/PageHeader'
import { useLang } from '../i18n'

// ---------------------------------------------------------------------------
// Screener categories, by screener id from backend/app/screeners.py (25 total).
// The brief lists six category names; every screener is placed in exactly one.
// Unmapped ids fall back to "general" so no screener ever disappears.
//   general (4):     diabetes_risk, vitamin_d_deficiency, thyroid_risk,
//                    pregnancy_complications_risk
//   heart (4):       hypertension_risk, heart_disease_risk, anemia_risk,
//                    blood_cancer_risk
//   respiratory (3): asthma_copd, lung_cancer_risk, covid_severity_risk
//   organ (8):       kidney_disease_risk, liver_disease_risk,
//                    diabetic_retinopathy_risk, breast_cancer_risk,
//                    oral_cancer_risk, brain_tumour_risk, parkinsons_risk,
//                    alzheimers_memory_risk
//   infectious (4):  tb_symptoms, hepatitis_risk, dengue_risk, malaria_risk
//   mental (2):      depression_phq2, anxiety_gad2
// ---------------------------------------------------------------------------
type ScreenerCategoryId = 'general' | 'heart' | 'respiratory' | 'organ' | 'infectious' | 'mental'

const SCREENER_CATEGORY: Record<string, ScreenerCategoryId> = {
  diabetes_risk: 'general',
  vitamin_d_deficiency: 'general',
  thyroid_risk: 'general',
  pregnancy_complications_risk: 'general',
  hypertension_risk: 'heart',
  heart_disease_risk: 'heart',
  anemia_risk: 'heart',
  blood_cancer_risk: 'heart',
  asthma_copd: 'respiratory',
  lung_cancer_risk: 'respiratory',
  covid_severity_risk: 'respiratory',
  kidney_disease_risk: 'organ',
  liver_disease_risk: 'organ',
  diabetic_retinopathy_risk: 'organ',
  breast_cancer_risk: 'organ',
  oral_cancer_risk: 'organ',
  brain_tumour_risk: 'organ',
  parkinsons_risk: 'organ',
  alzheimers_memory_risk: 'organ',
  tb_symptoms: 'infectious',
  hepatitis_risk: 'infectious',
  dengue_risk: 'infectious',
  malaria_risk: 'infectious',
  depression_phq2: 'mental',
  anxiety_gad2: 'mental',
}

const SCREENER_CATEGORY_ORDER: ScreenerCategoryId[] = [
  'general',
  'heart',
  'respiratory',
  'organ',
  'infectious',
  'mental',
]

function screenerCategory(id: string): ScreenerCategoryId {
  return SCREENER_CATEGORY[id] ?? 'general'
}

/** ~30 seconds per question, labelled as an estimate wherever shown. */
export function estimatedMinutes(questionCount: number | null | undefined): number | null {
  if (questionCount == null) return null
  return Math.max(1, Math.round((questionCount * 30) / 60))
}

function questionCount(s: Screener): number | null {
  const qc = s.questions_count ?? s.questions?.length
  return qc == null ? null : qc
}

/** Small inline stroke icons (one consistent style, no emoji as UI icons). */
function CategoryIcon({ id }: { id: ScreenerCategoryId }) {
  const common = {
    width: 22,
    height: 22,
    viewBox: '0 0 24 24',
    fill: 'none',
    stroke: 'currentColor',
    strokeWidth: 2,
    strokeLinecap: 'round' as const,
    strokeLinejoin: 'round' as const,
    'aria-hidden': true,
  }
  switch (id) {
    case 'general':
      return (
        <svg {...common}>
          <polyline points="22 12 18 12 15 21 9 3 6 12 2 12" />
        </svg>
      )
    case 'heart':
      return (
        <svg {...common}>
          <path d="M19 14c1.49-1.46 3-3.21 3-5.5A5.5 5.5 0 0 0 16.5 3c-1.76 0-3 .5-4.5 2-1.5-1.5-2.74-2-4.5-2A5.5 5.5 0 0 0 2 8.5c0 2.3 1.5 4.05 3 5.5l7 7Z" />
        </svg>
      )
    case 'respiratory':
      return (
        <svg {...common}>
          <path d="M17.7 7.7a2.5 2.5 0 1 1 1.8 4.3H2" />
          <path d="M9.6 4.6A2 2 0 1 1 11 8H2" />
          <path d="M12.6 19.4A2 2 0 1 0 14 16H2" />
        </svg>
      )
    case 'organ':
      return (
        <svg {...common}>
          <path d="m12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83Z" />
          <path d="m22 17.65-9.17 4.16a2 2 0 0 1-1.66 0L2 17.65" />
          <path d="m22 12.65-9.17 4.16a2 2 0 0 1-1.66 0L2 12.65" />
        </svg>
      )
    case 'infectious':
      return (
        <svg {...common}>
          <circle cx="12" cy="12" r="4" />
          <line x1="12" y1="2" x2="12" y2="5" />
          <line x1="12" y1="19" x2="12" y2="22" />
          <line x1="2" y1="12" x2="5" y2="12" />
          <line x1="19" y1="12" x2="22" y2="12" />
          <line x1="4.9" y1="4.9" x2="7" y2="7" />
          <line x1="17" y1="17" x2="19.1" y2="19.1" />
          <line x1="19.1" y1="4.9" x2="17" y2="7" />
          <line x1="7" y1="17" x2="4.9" y2="19.1" />
        </svg>
      )
    case 'mental':
      return (
        <svg {...common}>
          <circle cx="12" cy="12" r="10" />
          <path d="M8 14s1.5 2 4 2 4-2 4-2" />
          <line x1="9" y1="9" x2="9.01" y2="9" />
          <line x1="15" y1="9" x2="15.01" y2="9" />
        </svg>
      )
  }
}

const CATEGORY_ACCENTS: Record<ScreenerCategoryId, string> = {
  general: 'bg-emerald-50 text-emerald-800 border-emerald-200',
  heart: 'bg-rose-50 text-rose-800 border-rose-200',
  respiratory: 'bg-sky-50 text-sky-800 border-sky-200',
  organ: 'bg-amber-50 text-amber-800 border-amber-200',
  infectious: 'bg-violet-50 text-violet-800 border-violet-200',
  mental: 'bg-teal-50 text-teal-800 border-teal-200',
}

export default function HealthLab() {
  const { t } = useLang()
  const [screeners, setScreeners] = useState<Screener[]>([])
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)

  const loadScreeners = useCallback(() => {
    setLoading(true)
    setError('')
    healthLabApi
      .screeners()
      .then(setScreeners)
      .catch((e) => setError(e instanceof Error ? e.message : t('healthlab.loadFailed')))
      .finally(() => setLoading(false))
  }, [t])

  useEffect(() => {
    loadScreeners()
  }, [loadScreeners])

  const grouped = useMemo(() => {
    const groups: Record<ScreenerCategoryId, Screener[]> = {
      general: [],
      heart: [],
      respiratory: [],
      organ: [],
      infectious: [],
      mental: [],
    }
    for (const s of screeners) groups[screenerCategory(s.id)].push(s)
    return groups
  }, [screeners])

  const categoryLabel = (id: ScreenerCategoryId): string =>
    t(
      `healthlab.cat${
        id === 'general'
          ? 'General'
          : id === 'heart'
            ? 'Heart'
            : id === 'respiratory'
              ? 'Respiratory'
              : id === 'organ'
                ? 'Organ'
                : id === 'infectious'
                  ? 'Infectious'
                  : 'Mental'
      }`,
    )

  const questionLabel = (s: Screener): string => {
    const qc = questionCount(s)
    if (qc == null) return t('healthlab.unknownQuestions')
    return qc === 1 ? t('healthlab.oneQuestion') : t('healthlab.manyQuestions', { n: qc })
  }

  return (
    <div>
      {loading ? (
        <div className="page-head">
          <div>
            <div className="skeleton h-7 w-44 mb-2" />
            <div className="skeleton h-4 w-80 max-w-full" />
          </div>
        </div>
      ) : (
        <PageHeader
          title={t('healthlab.title')}
          sub={t('healthlab.sub', { n: screeners.length })}
        />
      )}
      <div className="alert alert-warning mb-4">
        {t('healthlab.disclaimer')}{' '}
        <span className="font-medium">{t('healthlab.ruleBasedNote')}</span>
      </div>
      {error && (
        <div className="mb-4">
          <LoadError message={error} onRetry={loadScreeners} />
        </div>
      )}
      {loading ? (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4" role="status" aria-label="Loading">
          {[0, 1, 2, 3, 4, 5].map((i) => (
            <div key={i} className="card">
              <div className="skeleton h-5 w-2/3 mb-3" />
              <div className="skeleton h-4 w-full mb-2" />
              <div className="skeleton h-4 w-1/2" />
            </div>
          ))}
        </div>
      ) : screeners.length === 0 && !error ? (
        <EmptyState title={t('healthlab.noScreeners')} body={t('healthlab.noScreenersBody')} />
      ) : (
        <div className="flex flex-col gap-8">
          {SCREENER_CATEGORY_ORDER.map((cat) => {
            const items = grouped[cat]
            if (items.length === 0) return null
            return (
              <section key={cat} aria-label={categoryLabel(cat)}>
                <div className="flex items-center gap-3 mb-3">
                  <span
                    className={`inline-flex items-center justify-center w-11 h-11 rounded-xl border ${CATEGORY_ACCENTS[cat]}`}
                  >
                    <CategoryIcon id={cat} />
                  </span>
                  <h2 className="section-title mb-0">{categoryLabel(cat)}</h2>
                </div>
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
                  {items.map((s) => {
                    const qc = questionCount(s)
                    const mins = estimatedMinutes(qc)
                    return (
                      <div key={s.id} className="card flex flex-col">
                        <div className="font-semibold text-gray-900">{s.name}</div>
                        <p className="text-sm text-gray-500 mt-1 flex-1">{s.description || ''}</p>
                        <p className="text-xs text-gray-500 mt-2">
                          {questionLabel(s)}
                          {mins != null && ` · ${t('healthlab.aboutTime', { n: mins })}`}
                        </p>
                        <Link to={`/health-lab/${s.id}`} className="btn btn-primary btn-sm mt-3 self-start">
                          {t('healthlab.start')}
                        </Link>
                      </div>
                    )
                  })}
                </div>
              </section>
            )
          })}
        </div>
      )}
    </div>
  )
}
