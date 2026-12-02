import { useEffect, useMemo, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import {
  diseaseApi,
  plural,
  type DiseaseFeature,
  type DiseaseModel,
  type DiseasePredictResult,
  type SymptomPredictResult,
} from '../api'
import Badge from '../components/Badge'
import EmptyState from '../components/EmptyState'
import PageHeader from '../components/PageHeader'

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

function RiskBadge({ band }: { band: string }) {
  const tone = band === 'high' ? 'red' : band === 'moderate' ? 'amber' : 'green'
  return <Badge tone={tone}>{band} risk</Badge>
}

function ProbBar({ value }: { value: number }) {
  const pctVal = Math.max(0, Math.min(100, value * 100))
  const color = value >= 0.67 ? '#dc2626' : value >= 0.34 ? '#d97706' : '#16a34a'
  return (
    <div
      className="h-2.5 bg-gray-100 rounded-full overflow-hidden"
      role="progressbar"
      aria-valuenow={Math.round(pctVal)}
      aria-valuemin={0}
      aria-valuemax={100}
      aria-label={`Probability ${pctVal.toFixed(0)} percent`}
    >
      <div className="h-full rounded-full" style={{ width: `${pctVal}%`, backgroundColor: color }} />
    </div>
  )
}

function SourceLine({ source }: { source: string | null }) {
  if (!source) return null
  return (
    <p className="text-xs text-gray-500 mt-1 break-words">
      Trained on:{' '}
      <a href={source} target="_blank" rel="noreferrer" className="break-all">
        {source}
      </a>
    </p>
  )
}

function Disclaimer({ text }: { text?: string }) {
  return (
    <div className="alert alert-warning">
      {text || 'Preliminary result only — not a diagnosis. Always consult a doctor for medical decisions.'}
    </div>
  )
}

// ---------------------------------------------------------------------------
// Disease Symptoms tab: searchable checklist of 132 symptoms -> top-5 ranking
// ---------------------------------------------------------------------------
function SymptomsTab({ models, symptomEntry }: { models: DiseaseModel[]; symptomEntry: DiseaseModel }) {
  const symptoms = symptomEntry.symptoms || []
  const [query, setQuery] = useState('')
  const [selected, setSelected] = useState<string[]>([])
  const [result, setResult] = useState<SymptomPredictResult | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase()
    if (!q) return symptoms
    return symptoms.filter((s) => prettySymptom(s).toLowerCase().includes(q) || s.toLowerCase().includes(q))
  }, [symptoms, query])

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
      setError(err instanceof Error ? err.message : 'Prediction failed')
    } finally {
      setBusy(false)
    }
  }

  return (
    <div>
      <p className="text-sm text-gray-600 mb-4">
        Tick every symptom you have, then predict. The checker ranks the conditions that best match your
        symptoms. It is a rough guide from a model trained on symptom templates — not a diagnosis.
      </p>
      <div className="card mb-4">
        <label className="label" htmlFor="symptom-search">
          Search symptoms
        </label>
        <input
          id="symptom-search"
          className="input"
          type="search"
          placeholder="Type to filter, e.g. cough"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
        <div className="flex flex-wrap items-center gap-2 mt-3">
          <span className="text-sm font-medium text-gray-700">
            {plural(selected.length, 'symptom')} selected
          </span>
          {selected.length > 0 && (
            <button className="btn btn-ghost btn-sm" onClick={() => setSelected([])}>
              Clear all
            </button>
          )}
          <span className="text-xs text-gray-500 ml-auto">
            {filtered.length} of {symptoms.length} symptoms shown
          </span>
        </div>
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-x-4 gap-y-1 mt-3 max-h-96 overflow-y-auto pr-1">
          {filtered.map((s) => (
            <label key={s} className="flex items-center gap-2 text-sm text-gray-700 py-1.5 cursor-pointer">
              <input type="checkbox" checked={selected.includes(s)} onChange={() => toggle(s)} />
              <span>{prettySymptom(s)}</span>
            </label>
          ))}
          {filtered.length === 0 && (
            <p className="text-sm text-gray-500 py-2">No symptoms match “{query}”.</p>
          )}
        </div>
        <div className="mt-4">
          <button className="btn btn-primary w-full sm:w-auto" disabled={busy || selected.length === 0} onClick={predict}>
            {busy ? 'Predicting…' : `Predict${selected.length > 0 ? ` (${selected.length})` : ''}`}
          </button>
          {selected.length === 0 && (
            <p className="text-xs text-gray-500 mt-2">Select at least one symptom to predict.</p>
          )}
        </div>
      </div>

      {error && <div className="alert alert-error mb-4">{error}</div>}

      {result && (
        <div className="card">
          <h2 className="section-title mb-1">Most likely conditions</h2>
          <p className="text-sm text-gray-500 mb-4">
            Based on {plural(result.symptoms_used.length, 'symptom')} you selected:{' '}
            {result.symptoms_used.map(prettySymptom).join(', ')}.
          </p>
          {result.ranked.length === 0 ? (
            <p className="text-sm text-gray-500">No matching conditions found for these symptoms.</p>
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
                    {model ? (
                      <Link
                        to={`/disease?tab=prediction&model=${encodeURIComponent(model.disease_id)}`}
                        className="text-sm mt-1.5 inline-block"
                      >
                        Open the {model.name} prediction form →
                      </Link>
                    ) : (
                      <p className="text-xs text-gray-500 mt-1.5">
                        No prediction form exists for this condition.
                      </p>
                    )}
                  </li>
                )
              })}
            </ol>
          )}
          <div className="mt-5 flex flex-col gap-3">
            <p className="text-xs text-gray-500">
              Symptom-checker test accuracy: {pct(result.test_accuracy)}
              {result.balanced_accuracy != null && ` · balanced accuracy ${pct(result.balanced_accuracy)}`}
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
          errors[f.key] = 'Enter a value.'
          continue
        }
        const n = Number(raw)
        if (Number.isNaN(n)) {
          errors[f.key] = 'Enter a number.'
          continue
        }
        if (f.min != null && n < f.min) errors[f.key] = `Must be at least ${f.min}.`
        else if (f.max != null && n > f.max) errors[f.key] = `Must be at most ${f.max}.`
        else inputs[f.key] = n
      } else {
        // yes_no and choice: the option value (a number) is what the model takes.
        if (raw === '') {
          errors[f.key] = 'Choose an option.'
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
      setError(err instanceof Error ? err.message : 'Prediction failed')
    } finally {
      setBusy(false)
    }
  }

  const yesNoOptions = (f: DiseaseFeature) => {
    const opts = f.options || []
    const yes = opts.find((o) => Number(o.value) === 1)
    const no = opts.find((o) => Number(o.value) === 0)
    return { yes: yes?.label || 'Yes', no: no?.label || 'No' }
  }

  if (result) {
    return (
      <div>
        <button className="btn btn-ghost btn-sm mb-3" onClick={onBack}>
          ← All diseases
        </button>
        <div className="card">
          <h2 className="section-title">{result.name} — your result</h2>
          <div className="mt-4 flex flex-wrap items-center gap-3">
            <span className="text-3xl font-bold tracking-tight text-gray-900">{pct(result.probability)}</span>
            <RiskBadge band={result.risk_band} />
          </div>
          <div className="mt-3">
            <ProbBar value={result.probability} />
          </div>
          <p className="text-sm text-gray-700 mt-3">
            Predicted class: <strong>{prettyLabel(result.predicted_class)}</strong>
          </p>
          {result.top_features.length > 0 && (
            <div className="mt-4">
              <h3 className="font-semibold text-sm text-gray-900 mb-2">What contributed most</h3>
              <ul className="flex flex-col gap-2">
                {result.top_features.map((tf) => (
                  <li key={tf.key} className="flex flex-wrap items-baseline justify-between gap-2 text-sm">
                    <span className="text-gray-700">{tf.label}</span>
                    <span className="text-gray-500">
                      value {tf.value} · contribution {tf.contribution > 0 ? '+' : ''}
                      {tf.contribution}
                    </span>
                  </li>
                ))}
              </ul>
            </div>
          )}
          <div className="mt-5 flex flex-col gap-3">
            <p className="text-xs text-gray-500">
              ML model test accuracy: {pct(result.test_accuracy)}
              {result.balanced_accuracy != null && ` · balanced accuracy ${pct(result.balanced_accuracy)}`}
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
              Check again
            </button>
            <button className="btn btn-secondary" onClick={onBack}>
              Back to all diseases
            </button>
          </div>
        </div>
      </div>
    )
  }

  return (
    <div className="max-w-2xl mx-auto">
      <button className="btn btn-ghost btn-sm mb-3" onClick={onBack}>
        ← All diseases
      </button>
      <PageHeader
        eyebrow="ML prediction"
        title={model.name}
        sub={model.description}
      />
      <div className="alert alert-info mb-4">
        ML model · test accuracy {pct(model.test_accuracy)}
        {model.balanced_accuracy != null && ` · balanced accuracy ${pct(model.balanced_accuracy)}`}
      </div>
      <form onSubmit={submit} className="card flex flex-col gap-4">
        {error && <div className="alert alert-error">{error}</div>}
        {features.length === 0 && <p className="text-sm text-gray-500">This model has no input fields.</p>}
        {features.map((f) => (
          <div key={f.key}>
            <label className="label" htmlFor={`f-${f.key}`}>
              {f.label}
              {f.unit ? ` (${f.unit})` : ''}
              {f.input_type === 'number' && f.min != null && f.max != null ? ` — ${f.min} to ${f.max}` : ''}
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
                <option value="">Select…</option>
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
          {busy ? 'Predicting…' : 'Predict'}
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
  if (selectedModel) return <ModelForm model={selectedModel} onBack={onBack} />

  const ml = models.filter((m) => m.type === 'ml')
  const ruleBased = models.filter((m) => m.type === 'rule_based')

  return (
    <div>
      <h2 className="section-title mb-1">ML models</h2>
      <p className="text-sm text-gray-500 mb-4">
        {plural(ml.length, 'trained ML model')} with measured test accuracy. Enter your values and get a
        preliminary risk estimate — not a diagnosis.
      </p>
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 mb-8">
        {ml.map((m) => (
          <div key={m.disease_id} className="card flex flex-col">
            <div className="flex items-center gap-2 mb-2">
              <Badge tone="green">ML model</Badge>
              <span className="text-xs text-gray-500">test accuracy {pct(m.test_accuracy)}</span>
            </div>
            <div className="font-semibold text-gray-900">{m.name}</div>
            <p className="text-sm text-gray-500 mt-1 flex-1">{m.description}</p>
            <SourceLine source={m.dataset_source} />
            <button className="btn btn-primary btn-sm mt-3 self-start" onClick={() => onSelectModel(m)}>
              Open prediction form
            </button>
          </div>
        ))}
      </div>

      <h2 className="section-title mb-1">Questionnaire screeners</h2>
      <p className="text-sm text-gray-500 mb-4">
        These {plural(ruleBased.length, 'disease')} have no ML model. They use the existing rule-based
        questionnaire screeners in the AI Health Lab — they are not machine learning.
      </p>
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
        {ruleBased.map((m) => (
          <div key={m.disease_id} className="card flex flex-col">
            <div className="flex items-center gap-2 mb-2">
              <Badge tone="gray">Rule-based screener</Badge>
            </div>
            <div className="font-semibold text-gray-900">{m.name}</div>
            <p className="text-sm text-gray-500 mt-1 flex-1">{m.description}</p>
            {m.screener_id && (
              <Link to={`/health-lab/${m.screener_id}`} className="text-sm mt-3 inline-block">
                Open questionnaire screener →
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
            Go to the symptom checker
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
  const [searchParams, setSearchParams] = useSearchParams()
  const tab = searchParams.get('tab') === 'prediction' ? 'prediction' : 'symptoms'
  const modelId = searchParams.get('model')
  const [models, setModels] = useState<DiseaseModel[] | null>(null)
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    diseaseApi
      .models()
      .then(setModels)
      .catch((e) => setError(e instanceof Error ? e.message : 'Failed to load disease models'))
      .finally(() => setLoading(false))
  }, [])

  const setTab = (t: 'symptoms' | 'prediction') => {
    setSearchParams(t === 'prediction' ? { tab: 'prediction' } : {})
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
        <div className="page-head">
          <div>
            <div className="skeleton h-7 w-52 mb-2" />
            <div className="skeleton h-4 w-80 max-w-full" />
          </div>
        </div>
      ) : (
        <PageHeader
          title="Disease Prediction"
          sub={
            models
              ? `${mlCount} ML models and ${ruleCount} rule-based questionnaire screeners, plus a symptom checker. Preliminary results only — not a diagnosis.`
              : 'ML disease prediction and symptom checker. Preliminary results only — not a diagnosis.'
          }
        />
      )}
      <div className="alert alert-warning mb-4">
        Preliminary result only — not a diagnosis. Always consult a doctor for medical decisions.
      </div>
      {error && <div className="alert alert-error mb-4">{error}</div>}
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
      ) : !models || models.length === 0 ? (
        <EmptyState title="No disease models available" body="Disease models will appear here." />
      ) : (
        <>
          <div className="flex gap-2 mb-5" role="tablist" aria-label="Disease tools">
            <button
              role="tab"
              aria-selected={tab === 'symptoms'}
              className={`btn ${tab === 'symptoms' ? 'btn-primary' : 'btn-secondary'}`}
              onClick={() => setTab('symptoms')}
            >
              Disease Symptoms
            </button>
            <button
              role="tab"
              aria-selected={tab === 'prediction'}
              className={`btn ${tab === 'prediction' ? 'btn-primary' : 'btn-secondary'}`}
              onClick={() => setTab('prediction')}
            >
              Disease Prediction
            </button>
          </div>
          {tab === 'symptoms' ? (
            symptomEntry ? (
              <SymptomsTab models={models} symptomEntry={symptomEntry} />
            ) : (
              <EmptyState title="Symptom checker unavailable" body="The symptom checker did not load." />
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
