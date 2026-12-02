import { useEffect, useState } from 'react'
import { useParams } from 'react-router-dom'
import { healthLabApi, type Screener as ScreenerType, ScreenResult } from '../api'
import { useAuth } from '../auth'
import { StatusBadge } from '../components/Badge'
import PageHeader from '../components/PageHeader'

export default function Screener() {
  const { id } = useParams()
  const { user } = useAuth()
  const [screener, setScreener] = useState<ScreenerType | null>(null)
  const [answers, setAnswers] = useState<Record<string, string>>({})
  const [result, setResult] = useState<ScreenResult | null>(null)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const [reviewMsg, setReviewMsg] = useState('')

  useEffect(() => {
    if (!id) return
    healthLabApi.screener(id).then(setScreener).catch((e) => setError(e instanceof Error ? e.message : 'Failed to load screener'))
  }, [id])

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!id) return
    setBusy(true)
    setError('')
    try {
      const res = await healthLabApi.screen(id, answers)
      setResult(res)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Screening failed')
    } finally {
      setBusy(false)
    }
  }

  const requestReview = async () => {
    const sid = result?.screening_id ?? result?.id
    if (!sid) return
    try {
      await healthLabApi.requestReview(sid)
      setReviewMsg('Doctor review requested. A doctor will review this screening.')
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to request review')
    }
  }

  if (error && !screener) return <div className="alert alert-error">{error}</div>
  if (!screener) return <div className="card" role="status" aria-label="Loading"><div className="skeleton h-6 w-1/2 mb-3" /><div className="skeleton h-4 w-full mb-2" /><div className="skeleton h-4 w-3/4" /></div>

  const questions = screener.questions || []

  return (
    <div className="max-w-lg mx-auto">
      <PageHeader eyebrow="Health screener" title={screener.name} sub={screener.description || undefined} />
      {!result ? (
        <form onSubmit={submit} className="card flex flex-col gap-4">
          {error && <div className="alert alert-error">{error}</div>}
          {questions.length === 0 && <p className="text-sm text-gray-500">No questions returned for this screener.</p>}
          {questions.map((q, idx) => (
            <div key={q.id}>
              <label className="label">{idx + 1}. {q.text}</label>
              {q.type === 'yes_no' && (
                <div className="flex gap-3 text-sm">
                  <label className="flex gap-1 items-center"><input type="radio" name={q.id} value="yes" checked={answers[q.id] === 'yes'} onChange={() => setAnswers((a) => ({ ...a, [q.id]: 'yes' }))} /> Yes</label>
                  <label className="flex gap-1 items-center"><input type="radio" name={q.id} value="no" checked={answers[q.id] === 'no'} onChange={() => setAnswers((a) => ({ ...a, [q.id]: 'no' }))} /> No</label>
                </div>
              )}
              {q.type === 'scale' && (
                <select className="input" value={answers[q.id] || ''} onChange={(e) => setAnswers((a) => ({ ...a, [q.id]: e.target.value }))} required>
                  <option value="">Select…</option>
                  <option value="0">Never / 0</option>
                  <option value="1">Rarely / 1</option>
                  <option value="2">Sometimes / 2</option>
                  <option value="3">Often / 3</option>
                  <option value="4">Always / 4</option>
                </select>
              )}
              {q.type === 'choice' && (
                <select className="input" value={answers[q.id] || ''} onChange={(e) => setAnswers((a) => ({ ...a, [q.id]: e.target.value }))} required>
                  <option value="">Select…</option>
                  {(q.options || []).map((o) => <option key={o} value={o}>{o}</option>)}
                </select>
              )}
            </div>
          ))}
          <button className="btn btn-primary" disabled={busy || questions.length === 0}>{busy ? 'Calculating…' : 'See my result'}</button>
        </form>
      ) : (
        <div className="card">
          <h2 className="font-semibold mb-2">Your result</h2>
          <StatusBadge status={result.band} />
          <p className="text-gray-700 mt-3">{result.result_text}</p>
          {result.recommendations && result.recommendations.length > 0 && (
            <ul className="list-disc ml-5 text-sm text-gray-600 mt-2">
              {result.recommendations.map((r, i) => <li key={i}>{r}</li>)}
            </ul>
          )}
          <div className="alert alert-warning mt-4">
            {result.disclaimer || 'Preliminary result only — not a diagnosis'}
          </div>
          {user && result.doctor_review_available !== false && (
            <button className="btn btn-primary mt-4" onClick={requestReview}>Request doctor review</button>
          )}
          {reviewMsg && <div className="alert alert-success mt-3">{reviewMsg}</div>}
          <button className="btn btn-outline mt-4 ml-2" onClick={() => { setResult(null); setAnswers({}) }}>Retake screener</button>
        </div>
      )}
    </div>
  )
}
