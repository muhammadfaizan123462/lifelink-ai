import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { healthLabApi, plural, Screener } from '../api'
import EmptyState from '../components/EmptyState'

export default function HealthLab() {
  const [screeners, setScreeners] = useState<Screener[]>([])
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    healthLabApi.screeners().then(setScreeners).catch((e) => setError(e instanceof Error ? e.message : 'Failed to load screeners')).finally(() => setLoading(false))
  }, [])

  return (
    <div>
      <h1 className="text-2xl font-bold mb-1">AI Health Lab</h1>
      <p className="text-gray-500 mb-2">{loading ? 'Loading screeners…' : `${plural(screeners.length, 'questionnaire-based health screener')}. Rule-based only — these are not ML models and not diagnoses.`}</p>
      <div className="bg-amber-50 border border-amber-200 text-amber-800 text-sm rounded-lg p-3 mb-4">
        Preliminary result only — not a diagnosis. Always consult a doctor for medical decisions.
      </div>
      {error && <div className="bg-red-50 text-red-700 text-sm p-2 rounded mb-4">{error}</div>}
      {loading ? (
        <EmptyState title="Loading screeners…" />
      ) : screeners.length === 0 && !error ? (
        <EmptyState title="No screeners available" body="Health screeners will appear here." />
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {screeners.map((s) => (
            <Link key={s.id} to={`/health-lab/${s.id}`} className="card block no-underline">
              <div className="font-semibold text-gray-900">{s.name}</div>
              <p className="text-sm text-gray-500 mt-1">{s.description || ''}</p>
              <p className="text-xs text-gray-400 mt-2">{(() => { const qc = s.questions_count ?? s.questions?.length; return qc == null ? '? questions' : plural(qc, 'question') })()}</p>
            </Link>
          ))}
        </div>
      )}
    </div>
  )
}
