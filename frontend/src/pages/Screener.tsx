import { useCallback, useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { healthLabApi, type Screener as ScreenerType, ScreenResult } from '../api'
import { useAuth } from '../auth'
import { StatusBadge } from '../components/Badge'
import LoadError from '../components/LoadError'
import PageHeader from '../components/PageHeader'
import { useLang } from '../i18n'
import { estimatedMinutes } from './HealthLab'

const SCALE_KEYS = [
  'healthlab.scale0',
  'healthlab.scale1',
  'healthlab.scale2',
  'healthlab.scale3',
  'healthlab.scale4',
]

export default function Screener() {
  const { t } = useLang()
  const { id } = useParams()
  const { user } = useAuth()
  const [screener, setScreener] = useState<ScreenerType | null>(null)
  const [answers, setAnswers] = useState<Record<string, string>>({})
  const [result, setResult] = useState<ScreenResult | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [reviewMsg, setReviewMsg] = useState('')

  const loadScreener = useCallback(() => {
    if (!id) return
    setError('')
    healthLabApi
      .screener(id)
      .then(setScreener)
      .catch((e) => setError(e instanceof Error ? e.message : t('healthlab.loadScreenerFailed')))
  }, [id, t])

  useEffect(() => {
    loadScreener()
  }, [loadScreener])

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!id) return
    setBusy(true)
    setError('')
    try {
      const res = await healthLabApi.screen(id, answers)
      setResult(res)
    } catch (err) {
      setError(err instanceof Error ? err.message : t('healthlab.screenFailed'))
    } finally {
      setBusy(false)
    }
  }

  const requestReview = async () => {
    const sid = result?.screening_id ?? result?.id
    if (!sid) return
    try {
      await healthLabApi.requestReview(sid)
      setReviewMsg(t('healthlab.reviewRequested'))
    } catch (err) {
      setError(err instanceof Error ? err.message : t('healthlab.reviewFailed'))
    }
  }

  if (error && !screener)
    return (
      <div className="max-w-lg mx-auto">
        <LoadError message={error} onRetry={loadScreener} />
      </div>
    )
  if (!screener) return <div className="card" role="status" aria-label="Loading"><div className="skeleton h-6 w-1/2 mb-3" /><div className="skeleton h-4 w-full mb-2" /><div className="skeleton h-4 w-3/4" /></div>

  const questions = screener.questions || []
  const questionCount = screener.questions_count ?? questions.length
  const mins = estimatedMinutes(questionCount)

  const questionLabel =
    questionCount === 1
      ? t('healthlab.oneQuestion')
      : t('healthlab.manyQuestions', { n: questionCount })

  return (
    <div className="max-w-lg mx-auto">
      <PageHeader eyebrow={t('healthlab.screenerEyebrow')} title={screener.name} sub={screener.description || undefined} />
      {questions.length > 0 && (
        <p className="text-sm text-gray-500 -mt-2 mb-4">
          {questionLabel}
          {mins != null && ` · ${t('healthlab.aboutTime', { n: mins })}`}
        </p>
      )}
      {!result ? (
        <form onSubmit={submit} className="card flex flex-col gap-4">
          {error && <div className="alert alert-error">{error}</div>}
          {questions.length === 0 && <p className="text-sm text-gray-500">{t('healthlab.noQuestions')}</p>}
          {questions.map((q, idx) => (
            <div key={q.id}>
              <label className="label">{idx + 1}. {q.text}</label>
              {q.type === 'yes_no' && (
                <div className="flex gap-3 text-sm">
                  <label className="flex gap-1 items-center"><input type="radio" name={q.id} value="yes" checked={answers[q.id] === 'yes'} onChange={() => setAnswers((a) => ({ ...a, [q.id]: 'yes' }))} /> {t('common.yes')}</label>
                  <label className="flex gap-1 items-center"><input type="radio" name={q.id} value="no" checked={answers[q.id] === 'no'} onChange={() => setAnswers((a) => ({ ...a, [q.id]: 'no' }))} /> {t('common.no')}</label>
                </div>
              )}
              {q.type === 'scale' && (
                <select className="input" value={answers[q.id] || ''} onChange={(e) => setAnswers((a) => ({ ...a, [q.id]: e.target.value }))} required>
                  <option value="">{t('common.select')}</option>
                  {SCALE_KEYS.map((key, i) => (
                    <option key={key} value={String(i)}>{t(key)}</option>
                  ))}
                </select>
              )}
              {q.type === 'choice' && (
                <select className="input" value={answers[q.id] || ''} onChange={(e) => setAnswers((a) => ({ ...a, [q.id]: e.target.value }))} required>
                  <option value="">{t('common.select')}</option>
                  {(q.options || []).map((o) => <option key={o} value={o}>{o}</option>)}
                </select>
              )}
            </div>
          ))}
          <button className="btn btn-primary" disabled={busy || questions.length === 0}>{busy ? t('healthlab.calculating') : t('healthlab.seeResult')}</button>
        </form>
      ) : (
        <div className="card">
          <h2 className="font-semibold mb-2">{t('healthlab.yourResult')}</h2>
          <StatusBadge status={result.band} />
          <p className="text-gray-700 mt-3">{result.result_text}</p>
          {result.recommendations && result.recommendations.length > 0 && (
            <ul className="list-disc ml-5 text-sm text-gray-600 mt-2">
              {result.recommendations.map((r, i) => <li key={i}>{r}</li>)}
            </ul>
          )}
          <div className="alert alert-warning mt-4">
            {result.disclaimer || t('healthlab.disclaimer')}
          </div>
          {user && result.doctor_review_available !== false && (
            <button className="btn btn-primary mt-4" onClick={requestReview}>{t('healthlab.requestReview')}</button>
          )}
          {reviewMsg && <div className="alert alert-success mt-3">{reviewMsg}</div>}
          <button className="btn btn-outline mt-4 ml-2" onClick={() => { setResult(null); setAnswers({}) }}>{t('healthlab.retake')}</button>
        </div>
      )}
    </div>
  )
}
