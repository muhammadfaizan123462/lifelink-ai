import { useCallback, useEffect, useMemo, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import {
  diseaseApi,
  type DiseaseFeature,
  type DiseaseModel,
  type DiseasePredictResult,
  type SymptomPredictResult,
} from '../api'
import Badge from '../components/Badge'
import EmptyState from '../components/EmptyState'
import LoadError from '../components/LoadError'
import PageHeader from '../components/PageHeader'
import { useLang } from '../i18n'

/** Test accuracy arrives as a fraction from the API — always format it, never hardcode a number. */
function pct(x: number | null | undefined): string {
  if (x == null || Number.isNaN(x)) return '—'
  return `${(x * 100).toFixed(1)}%`
}

function prettySymptom(s: string): string {
  return s.replace(/_/g, ' ').replace(/^\w/, (c) => c.toUpperCase())
}

function prettyLabel(s: string): string {
  return s.replace(/_/g, ' ')
}

function normName(s: string): string {
  return s.toLowerCase().trim().replace(/\s+/g, ' ')
}

/** Link a ranked symptom-checker disease to its ML prediction form when one exists. */
function findModelForDisease(disease: string, models: DiseaseModel[]): DiseaseModel | undefined {
  const d = normName(disease)
  return models.find((m) => {
    if (m.type !== 'ml') return false
    const n = normName(m.name)
    return n === d || n.replace(/ risk$/, '') === d
  })
}

// ---------------------------------------------------------------------------
// Symptom categories (body systems). Every one of the 132 symptoms from the
// API symptom model (backend/app/ml_models/symptoms.json) is assigned to
// exactly one category by keyword, first match wins; anything unmatched falls
// back to "general" so every symptom stays reachable. Verified against the
// real list: general 31, skin 18, digestive 24, respiratory 12, heart 12,
// neurological 16, muscles 11, urinary 8 = 132.
// ---------------------------------------------------------------------------
type SymptomCategoryId =
  | 'general'
  | 'skin'
  | 'digestive'
  | 'respiratory'
  | 'heart'
  | 'neuro'
  | 'muscles'
  | 'urinary'

const SYMPTOM_CATEGORY_RULES: { id: SymptomCategoryId; keywords: string[] }[] = [
  { id: 'urinary', keywords: ['urine', 'urination', 'micturition', 'bladder', 'polyuria'] },
  {
    id: 'digestive',
    keywords: [
      'stomach', 'abdom', 'belly', 'bowel', 'anal', 'anus', 'stool', 'diarrhoea',
      'constipation', 'acidity', 'ulcer', 'tongue', 'appetite', 'hunger', 'nausea',
      'vomit', 'indigestion', 'liver', 'yellowish_skin', 'yellowing_of_eyes', 'gases',
    ],
  },
  {
    id: 'skin',
    keywords: [
      'skin', 'itch', 'rash', 'nail', 'blister', 'pimple', 'blackhead', 'scurr',
      'peel', 'sore_around_nose', 'crust', 'ooze', 'dusting', 'dischromic',
      'red_spots', 'lips',
    ],
  },
  {
    id: 'respiratory',
    keywords: ['cough', 'breath', 'sneez', 'throat', 'nose', 'sinus', 'congestion', 'phlegm', 'sputum'],
  },
  {
    id: 'heart',
    keywords: [
      'heart', 'chest_pain', 'palpitat', 'vein', 'vessel', 'swollen_legs',
      'swollen_extremeties', 'fluid_overload', 'cold_hands', 'bruis', 'painful_walking',
    ],
  },
  {
    id: 'neuro',
    keywords: [
      'headache', 'dizz', 'slurred_speech', 'spinning', 'balance', 'unsteadiness',
      'weakness_of_one_body_side', 'weakness_in_limbs', 'smell', 'sensorium', 'coma',
      'concentration', 'visual', 'vision', 'pain_behind_the_eyes', 'movement_stiffness',
    ],
  },
  {
    id: 'muscles',
    keywords: ['joint', 'muscle', 'knee_pain', 'hip_joint_pain', 'stiff_neck', 'neck_pain', 'back_pain', 'cramp'],
  },
]

function symptomCategory(s: string): SymptomCategoryId {
  for (const rule of SYMPTOM_CATEGORY_RULES) {
    if (rule.keywords.some((k) => s.includes(k))) return rule.id
  }
  return 'general'
}

const SYMPTOM_CATEGORY_ORDER: SymptomCategoryId[] = [
  'general',
  'skin',
  'digestive',
  'respiratory',
  'heart',
  'neuro',
  'muscles',
  'urinary',
]

/** Common symptoms offered as quick chips — only shown when present in the real list. */
const QUICK_SYMPTOMS = ['high_fever', 'headache', 'cough', 'fatigue']

function RiskBadge({ band }: { band: string }) {
  const { t } = useLang()
  const tone = band === 'high' ? 'red' : band === 'moderate' ? 'amber' : 'green'
  const label =
    band === 'high'
      ? t('disease.riskHigh')
      : band === 'moderate'
        ? t('disease.riskModerate')
        : band === 'low'
          ? t('disease.riskLow')
          : `${band} risk`
  return <Badge tone={tone}>{label}</Badge>
}

function ProbBar({ value }: { value: number }) {
  const { t } = useLang()
  const pctVal = Math.max(0, Math.min(100, value * 100))
  const color = value >= 0.67 ? '#dc2626' : value >= 0.34 ? '#d97706' : '#16a34a'
  return (
    <div
      className="h-2.5 bg-gray-100 rounded-full overflow-hidden"
      role="progressbar"
      aria-valuenow={Math.round(pctVal)}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-label={t('disease.probabilityLabel', { n: pctVal.toFixed(0) })}
    >
      <div className="h-full rounded-full" style={{ width: `${pctVal}%`, backgroundColor: color }} />
    </div>
  )
}

function SourceLine({ source }: { source: string | null }) {
  const { t } = useLang()
  if (!source) return null
  return (
    <p className="text-xs text-gray-500 mt-1 break-words">
      {t('disease.trainedOn')}{' '}
      <a href={source} target="_blank" rel="noreferrer" className="break-all">
        {source}
      </a>
    </p>
  )
}

function Disclaimer({ text }: { text?: string }) {
  const { t } = useLang()
  return <div className="alert alert-warning">{text || t('disease.disclaimerDefault')}</div>
}

/** Red-flag triage — shown first, above everything on the Symptoms tab. */
function RedFlagTriage() {
  const { t } = useLang()
  return (
    <div className="alert alert-error mb-4" role="alert">
      <p className="font-semibold">{t('disease.redFlagTitle')}</p>
      <p className="mt-1">{t('disease.redFlagBody')}</p>
      <div className="flex flex-wrap items-center gap-3 mt-3">
        <a className="btn btn-primary btn-sm" href="tel:1122">
          {t('disease.redFlagCall')}
        </a>
        <a href="tel:115" className="text-sm font-semibold">
          {t('disease.redFlagAlso')}
        </a>
      </div>
    </div>
  )
}

// ---------------------------------------------------------------------------
// Disease Symptoms tab: staged selection — big search, body-system categories,
// large selectable chips — then a "Possible causes" ranking
// ---------------------------------------------------------------------------
function SymptomsTab({ models, symptomEntry }: { models: DiseaseModel[]; symptomEntry: DiseaseModel }) {
  const { t } = useLang()
  const symptoms = symptomEntry.symptoms || []
  const [query, setQuery] = useState('')
  const [category, setCategory] = useState<'all' | SymptomCategoryId>('all')
  const [selected, setSelected] = useState<string[]>([])
  const [consented, setConsented] = useState(false)
  const [result, setResult] = useState<SymptomPredictResult | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const categoryCounts = useMemo(() => {
    const counts: Record<SymptomCategoryId, number> = {
      general: 0,
      skin: 0,
      digestive: 0,
      respiratory: 0,
      heart: 0,
      neuro: 0,
      muscles: 0,
      urinary: 0,
    }
    for (const s of symptoms) counts[symptomCategory(s)] += 1
    return counts
  }, [symptoms])

  const categoryLabel = (id: SymptomCategoryId): string => t(`disease.cat${id[0].toUpperCase()}${id.slice(1)}`)

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase()
    return symptoms.filter((s) => {
      if (category !== 'all' && symptomCategory(s) !== category) return false
      if (!q) return true
      return prettySymptom(s).toLowerCase().includes(q) || s.toLowerCase().includes(q)
    })
  }, [symptoms, query, category])

  const quickChips = QUICK_SYMPTOMS.filter((s) => symptoms.includes(s))

  const toggle = (s: string) => {
    setSelected((prev) => (prev.includes(s) ? prev.filter((x) => x !== s) : [...prev, s]))
  }

  const predict = async () => {
    setBusy(true)
    setError('')
    setResult(null)
    try {
      setResult(await diseaseApi.predictSymptoms(selected))
    } catch (err) {
      setError(err instanceof Error ? err.message : t('disease.predictionFailed'))
    } finally {
      setBusy(false)
    }
  }

  return (
    <div>
      <RedFlagTriage />
      <p className="text-sm text-gray-600 mb-4">{t('disease.symptomsIntro')}</p>

      {/* Stage 1 — big search + common-symptom quick chips */}
      <div className="card mb-4">
        <label className="label" htmlFor="symptom-search">
          {t('disease.searchLabel')}
        </label>
        <input
          id="symptom-search"
          className="input"
          type="search"
          placeholder={t('disease.searchPlaceholder')}
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
        {quickChips.length > 0 && (
          <div className="mt-3">
            <span className="text-sm font-medium text-gray-700">{t('disease.commonSymptoms')}</span>
            <div className="flex flex-wrap gap-2 mt-2">
              {quickChips.map((s) => (
                <button
                  key={s}
                  type="button"
                  className="chip-btn"
                  aria-pressed={selected.includes(s)}
                  onClick={() => toggle(s)}
                >
                  {prettySymptom(s)}
                </button>
              ))}
            </div>
          </div>
        )}

        {/* Stage 2 — categories by body system */}
        <div className="mt-5">
          <span className="text-sm font-medium text-gray-700">{t('disease.categoryLabel')}</span>
          <div className="flex flex-wrap gap-2 mt-2" role="group" aria-label={t('disease.categoryLabel')}>
            <button
              type="button"
              className="chip-btn"
              aria-pressed={category === 'all'}
              onClick={() => setCategory('all')}
            >
              {t('disease.catAll')} ({symptoms.length})
            </button>
            {SYMPTOM_CATEGORY_ORDER.map((id) => (
              <button
                key={id}
                type="button"
                className="chip-btn"
                aria-pressed={category === id}
                onClick={() => setCategory(id)}
              >
                {categoryLabel(id)} ({categoryCounts[id]})
              </button>
            ))}
          </div>
        </div>

        {/* Stage 3 — selection */}
        <div className="flex flex-wrap items-center gap-2 mt-5">
          <span className="text-sm font-medium text-gray-700">
            {t('disease.selectedCount', { n: selected.length })}
          </span>
          {selected.length > 0 && (
            <button className="btn btn-ghost btn-sm" onClick={() => setSelected([])}>
              {t('disease.clearAll')}
            </button>
          )}
          <span className="text-xs text-gray-500 ms-auto">
            {t('disease.shownCount', { shown: filtered.length, total: symptoms.length })}
          </span>
        </div>
        <div className="flex flex-wrap gap-2 mt-3 max-h-96 overflow-y-auto pr-1">
          {filtered.map((s) => (
            <button
              key={s}
              type="button"
              className="chip-btn"
              aria-pressed={selected.includes(s)}
              onClick={() => toggle(s)}
            >
              {prettySymptom(s)}
            </button>
          ))}
          {filtered.length === 0 && (
            <p className="text-sm text-gray-500 py-2">{t('disease.noMatch', { q: query })}</p>
          )}
        </div>

        <div className="mt-5">
          <label className="flex items-start gap-2 text-sm text-gray-700 cursor-pointer">
            <input
              type="checkbox"
              className="mt-0.5"
              checked={consented}
              onChange={(e) => setConsented(e.target.checked)}
            />
            <span>{t('disease.consent')}</span>
          </label>
          <button
            className="btn btn-primary w-full sm:w-auto mt-3"
            disabled={busy || selected.length === 0 || !consented}
            onClick={predict}
          >
            {busy ? t('disease.predicting') : `${t('disease.predict')}${selected.length > 0 ? ` (${selected.length})` : ''}`}
          </button>
          {selected.length === 0 && (
            <p className="text-xs text-gray-500 mt-2">{t('disease.selectAtLeastOne')}</p>
          )}
          {selected.length > 0 && !consented && (
            <p className="text-xs text-gray-500 mt-2">{t('disease.consentRequired')}</p>
          )}
        </div>
      </div>

      {error && (
        <div className="mb-4">
          <LoadError message={error} onRetry={predict} />
        </div>
      )}

      {result && (
        <div className="card">
          <h2 className="section-title mb-1">{t('disease.resultsTitle')}</h2>
          <p className="text-sm text-gray-500 mb-4">
            {t('disease.resultsBasedOn', {
              n: result.symptoms_used.length,
              list: result.symptoms_used.map(prettySymptom).join(', '),
            })}
          </p>
          {result.ranked.length === 0 ? (
            <p className="text-sm text-gray-500">{t('disease.noConditions')}</p>
          ) : (
            <ol className="flex flex-col gap-4">
              {result.ranked.map((r, i) => {
                const model = findModelForDisease(r.disease, models)
                return (
                  <li key={`${r.disease}-${i}`}>
                    <div className="flex flex-wrap items-baseline justify-between gap-2">
                      <span className="font-semibold text-gray-900">
                        {i + 1}. {r.disease.trim()}
                      </span>
                      <span className="text-sm font-semibold text-gray-900">{pct(r.probability)}</span>
                    </div>
                    <div className="mt-1.5">
                      <ProbBar value={r.probability} />
                    </div>
                    <p className="text-xs text-gray-500 mt-1.5">
                      {t('disease.matchScore')} — {t('disease.matchScoreNote')}
                    </p>
                    {model ? (
                      <Link
                        to={`/disease?tab=prediction&model=${encodeURIComponent(model.disease_id)}`}
                        className="text-sm mt-1.5 inline-block"
                      >
                        {t('disease.openForm', { name: model.name })} →
                      </Link>
                    ) : (
                      <p className="text-xs text-gray-500 mt-1.5">{t('disease.noForm')}</p>
                    )}
                  </li>
                )
              })}
            </ol>
          )}
          <div className="mt-5 flex flex-col gap-3">
            <div>
              <h3 className="font-semibold text-sm text-gray-900">{t('disease.limitationsTitle')}</h3>
              <p className="text-sm text-gray-600 mt-1">{t('disease.limitationsBody')}</p>
            </div>
            <div>
              <h3 className="font-semibold text-sm text-gray-900">{t('disease.urgentCareTitle')}</h3>
              <p className="text-sm text-gray-600 mt-1">
                {t('disease.urgentCareBody')}{' '}
                <a href="tel:1122" className="font-semibold">
                  {t('disease.redFlagCall')}
                </a>
              </p>
            </div>
            <div>
              <h3 className="font-semibold text-sm text-gray-900">{t('disease.nextStepsTitle')}</h3>
              <p className="text-sm text-gray-600 mt-1">{t('disease.nextStepsBody')}</p>
            </div>
            <p className="text-xs text-gray-500">
              {t('disease.symptomAccuracy', { acc: pct(result.test_accuracy) })}
              {result.balanced_accuracy != null &&
                ` · ${t('disease.balancedAccuracy', { acc: pct(result.balanced_accuracy) })}`}
            </p>
            <SourceLine source={result.dataset_source} />
            {result.data_note && <div className="alert alert-info">{result.data_note}</div>}
            <Disclaimer text={result.disclaimer} />
          </div>
        </div>
      )}
    </div>
  )
}

// ---------------------------------------------------------------------------
// ML prediction form for one disease, rendered from the API feature list
// ---------------------------------------------------------------------------
function ModelForm({ model, onBack }: { model: DiseaseModel; onBack: () => void }) {
  const { t } = useLang()
  const features = model.features || []
  const [values, setValues] = useState<Record<string, string>>(() => {
    const init: Record<string, string> = {}
    for (const f of features) {
      init[f.key] = f.default != null ? String(f.default) : ''
    }
    return init
  })
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({})
  const [result, setResult] = useState<DiseasePredictResult | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const setValue = (key: string, v: string) => {
    setValues((prev) => ({ ...prev, [key]: v }))
    setFieldErrors((prev) => {
      if (!prev[key]) return prev
      const next = { ...prev }
      delete next[key]
      return next
    })
  }

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setResult(null)
    const inputs: Record<string, unknown> = {}
    const errors: Record<string, string> = {}
    for (const f of features) {
      const raw = (values[f.key] ?? '').trim()
      if (f.input_type === 'number') {
        if (raw === '') {
          errors[f.key] = t('disease.enterValue')
          continue
        }
        const n = Number(raw)
        if (Number.isNaN(n)) {
          errors[f.key] = t('disease.enterNumber')
          continue
        }
        if (f.min != null && n < f.min) errors[f.key] = t('disease.atLeast', { min: f.min })
        else if (f.max != null && n > f.max) errors[f.key] = t('disease.atMost', { max: f.max })
        else inputs[f.key] = n
      } else {
        // yes_no and choice: the option value (a number) is what the model takes.
        if (raw === '') {
          errors[f.key] = t('disease.chooseOption')
          continue
        }
        inputs[f.key] = Number(raw)
      }
    }
    setFieldErrors(errors)
    if (Object.keys(errors).length > 0) return
    setBusy(true)
    try {
      setResult(await diseaseApi.predict(model.disease_id, inputs))
    } catch (err) {
      setError(err instanceof Error ? err.message : t('disease.predictionFailed'))
    } finally {
      setBusy(false)
    }
  }

  const yesNoOptions = (f: DiseaseFeature) => {
    const opts = f.options || []
    const yes = opts.find((o) => Number(o.value) === 1)
    const no = opts.find((o) => Number(o.value) === 0)
    return { yes: yes?.label || t('common.yes'), no: no?.label || t('common.no') }
  }

  if (result) {
    return (
      <div>
        <button className="btn btn-ghost btn-sm mb-3" onClick={onBack}>
          ← {t('disease.backAll')}
        </button>
        <div className="card">
          <h2 className="section-title">{t('disease.resultTitle', { name: result.name })}</h2>
          <div className="mt-4 flex flex-wrap items-center gap-3">
            <span className="text-3xl font-bold tracking-tight text-gray-900">{pct(result.probability)}</span>
            <RiskBadge band={result.risk_band} />
          </div>
          <div className="mt-3">
            <ProbBar value={result.probability} />
          </div>
          <p className="text-sm text-gray-700 mt-3">
            {t('disease.predictedClass')} <strong>{prettyLabel(result.predicted_class)}</strong>
          </p>
          {result.top_features.length > 0 && (
            <div className="mt-4">
              <h3 className="font-semibold text-sm text-gray-900 mb-2">{t('disease.topFeatures')}</h3>
              <ul className="flex flex-col gap-2">
                {result.top_features.map((tf) => (
                  <li key={tf.key} className="flex flex-wrap items-baseline justify-between gap-2 text-sm">
                    <span className="text-gray-700">{tf.label}</span>
                    <span className="text-gray-500">
                      {t('disease.featureDetail', {
                        value: tf.value,
                        contribution: `${tf.contribution > 0 ? '+' : ''}${tf.contribution}`,
                      })}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          )}
          <div className="mt-5 flex flex-col gap-3">
            <p className="text-xs text-gray-500">
              {t('disease.mlAccuracy', { acc: pct(result.test_accuracy) })}
              {result.balanced_accuracy != null &&
                ` · ${t('disease.balancedAccuracy', { acc: pct(result.balanced_accuracy) })}`}
            </p>
            <SourceLine source={result.dataset_source} />
            <Disclaimer text={result.disclaimer} />
          </div>
          <div className="mt-4 flex gap-2 flex-wrap">
            <button
              className="btn btn-primary"
              onClick={() => {
                setResult(null)
                setError('')
              }}
            >
              {t('disease.checkAgain')}
            </button>
            <button className="btn btn-secondary" onClick={onBack}>
              {t('disease.backToAllDiseases')}
            </button>
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className="max-w-2xl mx-auto">
      <button className="btn btn-ghost btn-sm mb-3" onClick={onBack}>
        ← {t('disease.backAll')}
      </button>
      <PageHeader
        eyebrow={t('disease.mlPredictionEyebrow')}
        title={model.name}
        sub={model.description}
      />
      <div className="alert alert-info mb-4">
        {t('disease.mlBadge')} · {t('disease.testAccuracyLabel', { acc: pct(model.test_accuracy) })}
        {model.balanced_accuracy != null &&
          ` · ${t('disease.balancedAccuracy', { acc: pct(model.balanced_accuracy) })}`}
      </div>
      <form onSubmit={submit} className="card flex flex-col gap-4">
        {error && <div className="alert alert-error">{error}</div>}
        {features.length === 0 && <p className="text-sm text-gray-500">{t('disease.noFields')}</p>}
        {features.map((f) => (
          <div key={f.key}>
            <label className="label" htmlFor={`f-${f.key}`}>
              {f.label}
              {f.unit ? ` (${f.unit})` : ''}
              {f.input_type === 'number' && f.min != null && f.max != null
                ? ` — ${t('disease.rangeLabel', { min: f.min, max: f.max })}`
                : ''}
            </label>
            {f.input_type === 'number' && (
              <input
                id={`f-${f.key}`}
                className="input"
                type="number"
                step="any"
                min={f.min ?? undefined}
                max={f.max ?? undefined}
                value={values[f.key] ?? ''}
                onChange={(e) => setValue(f.key, e.target.value)}
                inputMode="decimal"
              />
            )}
            {f.input_type === 'yes_no' && (
              <div className="flex gap-4 text-sm" role="radiogroup" aria-label={f.label}>
                {(() => {
                  const { yes, no } = yesNoOptions(f)
                  return (
                    <>
                      <label className="flex gap-1.5 items-center cursor-pointer">
                        <input
                          type="radio"
                          name={f.key}
                          value="1"
                          checked={values[f.key] === '1'}
                          onChange={() => setValue(f.key, '1')}
                        />
                        {yes}
                      </label>
                      <label className="flex gap-1.5 items-center cursor-pointer">
                        <input
                          type="radio"
                          name={f.key}
                          value="0"
                          checked={values[f.key] === '0'}
                          onChange={() => setValue(f.key, '0')}
                        />
                        {no}
                      </label>
                    </>
                  )
                })()}
              </div>
            )}
            {f.input_type === 'choice' && (
              <select
                id={`f-${f.key}`}
                className="input"
                value={values[f.key] ?? ''}
                onChange={(e) => setValue(f.key, e.target.value)}
              >
                <option value="">{t('common.select')}</option>
                {(f.options || []).map((o) => (
                  <option key={String(o.value)} value={String(o.value)}>
                    {o.label}
                  </option>
                ))}
              </select>
            )}
            {fieldErrors[f.key] && <p className="text-sm text-brand-700 mt-1">{fieldErrors[f.key]}</p>}
          </div>
        ))}
        <button className="btn btn-primary" disabled={busy || features.length === 0}>
          {busy ? t('disease.predicting') : t('disease.predict')}
        </button>
        <Disclaimer />
      </form>
    </div>
  )
}

// ---------------------------------------------------------------------------
// Disease Prediction tab: cards for every disease
// ---------------------------------------------------------------------------
function PredictionTab({
  models,
  symptomEntry,
  selectedModel,
  onSelectModel,
  onBack,
  onSymptomsTab,
}: {
  models: DiseaseModel[]
  symptomEntry: DiseaseModel | undefined
  selectedModel: DiseaseModel | undefined
  onSelectModel: (m: DiseaseModel) => void
  onBack: () => void
  onSymptomsTab: () => void
}) {
  const { t } = useLang()
  if (selectedModel) return <ModelForm model={selectedModel} onBack={onBack} />

  const ml = models.filter((m) => m.type === 'ml')
  const ruleBased = models.filter((m) => m.type === 'rule_based')

  return (
    <div>
      <h2 className="section-title mb-1">{t('disease.mlTitle')}</h2>
      <p className="text-sm text-gray-500 mb-4">{t('disease.mlIntro', { n: ml.length })}</p>
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 mb-8">
        {ml.map((m) => (
          <div key={m.disease_id} className="card flex flex-col">
            <div className="flex items-center gap-2 mb-2">
              <Badge tone="green">{t('disease.mlBadge')}</Badge>
              <span className="text-xs text-gray-500">
                {t('disease.testAccuracyLabel', { acc: pct(m.test_accuracy) })}
              </span>
            </div>
            <div className="font-semibold text-gray-900">{m.name}</div>
            <p className="text-sm text-gray-500 mt-1 flex-1">{m.description}</p>
            <SourceLine source={m.dataset_source} />
            <button className="btn btn-primary btn-sm mt-3 self-start" onClick={() => onSelectModel(m)}>
              {t('disease.openPredictionForm')}
            </button>
          </div>
        ))}
      </div>

      <h2 className="section-title mb-1">{t('disease.ruleTitle')}</h2>
      <p className="text-sm text-gray-500 mb-4">{t('disease.ruleIntro', { n: ruleBased.length })}</p>
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
        {ruleBased.map((m) => (
          <div key={m.disease_id} className="card flex flex-col">
            <div className="flex items-center gap-2 mb-2">
              <Badge tone="gray">{t('disease.ruleBadge')}</Badge>
            </div>
            <div className="font-semibold text-gray-900">{m.name}</div>
            <p className="text-sm text-gray-500 mt-1 flex-1">{m.description}</p>
            {m.screener_id && (
              <Link to={`/health-lab/${m.screener_id}`} className="text-sm mt-3 inline-block">
                {t('disease.openScreener')} →
              </Link>
            )}
          </div>
        ))}
      </div>

      {symptomEntry && (
        <div className="card mt-8">
          <div className="font-semibold text-gray-900">{symptomEntry.name}</div>
          <p className="text-sm text-gray-500 mt-1">{symptomEntry.description}</p>
          <button className="btn btn-secondary btn-sm mt-3" onClick={onSymptomsTab}>
            {t('disease.goToChecker')}
          </button>
        </div>
      )}
    </div>
  )
}

// ---------------------------------------------------------------------------
// Page
// ---------------------------------------------------------------------------
export default function Disease() {
  const { t } = useLang()
  const [searchParams, setSearchParams] = useSearchParams()
  const tab = searchParams.get('tab') === 'prediction' ? 'prediction' : 'symptoms'
  const modelId = searchParams.get('model')
  const [models, setModels] = useState<DiseaseModel[] | null>(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)

  const loadModels = useCallback(() => {
    setLoading(true)
    setError('')
    diseaseApi
      .models()
      .then(setModels)
      .catch((e) => setError(e instanceof Error ? e.message : t('disease.loadFailed')))
      .finally(() => setLoading(false))
  }, [t])

  useEffect(() => {
    loadModels()
  }, [loadModels])

  const setTab = (t2: 'symptoms' | 'prediction') => {
    setSearchParams(t2 === 'prediction' ? { tab: 'prediction' } : {})
  }
  const selectModel = (m: DiseaseModel) => {
    setSearchParams({ tab: 'prediction', model: m.disease_id })
  }
  const clearModel = () => setSearchParams({ tab: 'prediction' })

  const symptomEntry = models?.find((m) => m.type === 'symptom_model')
  const selectedModel =
    tab === 'prediction' && modelId
      ? models?.find((m) => m.disease_id === modelId && m.type === 'ml')
      : undefined
  const mlCount = models?.filter((m) => m.type === 'ml').length ?? 0
  const ruleCount = models?.filter((m) => m.type === 'rule_based').length ?? 0

  return (
    <div>
      {loading ? (
        // Header skeleton matches the loaded PageHeader (title + subtitle),
        // and the tab buttons are reserved too, so nothing shifts on load.
        <>
          <div className="page-head">
            <div>
              <div className="skeleton h-8 w-52 mb-2" />
              <div className="skeleton h-4 w-80 max-w-full" />
            </div>
          </div>
          <div className="flex gap-2 mb-5" aria-hidden="true">
            <div className="skeleton h-10 w-40 rounded-lg" />
            <div className="skeleton h-10 w-40 rounded-lg" />
          </div>
        </>
      ) : (
        <PageHeader
          title={t('disease.title')}
          sub={
            models
              ? t('disease.subWithCounts', { ml: mlCount, rule: ruleCount })
              : t('disease.subFallback')
          }
        />
      )}
      <div className="alert alert-warning mb-4">{t('disease.disclaimerDefault')}</div>
      {error && (
        <div className="mb-4">
          <LoadError message={error} onRetry={loadModels} />
        </div>
      )}
      {loading ? (
        // Skeleton cards match the loaded model cards (badge row + title +
        // description + button), so the grid doesn't jump when data arrives.
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4" role="status" aria-label="Loading">
          {[0, 1, 2, 3, 4, 5].map((i) => (
            <div key={i} className="card flex flex-col min-h-[200px]">
              <div className="skeleton h-5 w-24 mb-3" />
              <div className="skeleton h-5 w-2/3 mb-3" />
              <div className="skeleton h-4 w-full mb-2" />
              <div className="skeleton h-4 w-1/2 mb-4" />
              <div className="skeleton h-8 w-28 mt-auto rounded-lg" />
            </div>
          ))}
        </div>
      ) : !models || models.length === 0 ? (
        <EmptyState title={t('disease.noModels')} body={t('disease.noModelsBody')} />
      ) : (
        <>
          <div className="flex gap-2 mb-5" role="tablist" aria-label="Disease tools">
            <button
              role="tab"
              aria-selected={tab === 'symptoms'}
              className={`btn ${tab === 'symptoms' ? 'btn-primary' : 'btn-secondary'}`}
              onClick={() => setTab('symptoms')}
            >
              {t('disease.tabSymptoms')}
            </button>
            <button
              role="tab"
              aria-selected={tab === 'prediction'}
              className={`btn ${tab === 'prediction' ? 'btn-primary' : 'btn-secondary'}`}
              onClick={() => setTab('prediction')}
            >
              {t('disease.tabPrediction')}
            </button>
          </div>
          {tab === 'symptoms' ? (
            symptomEntry ? (
              <SymptomsTab models={models} symptomEntry={symptomEntry} />
            ) : (
              <EmptyState title={t('disease.checkerUnavailable')} body={t('disease.checkerUnavailableBody')} />
            )
          ) : (
            <PredictionTab
              models={models}
              symptomEntry={symptomEntry}
              selectedModel={selectedModel}
              onSelectModel={selectModel}
              onBack={clearModel}
              onSymptomsTab={() => setTab('symptoms')}
            />
          )}
        </>
      )}
    </div>
  )
}
