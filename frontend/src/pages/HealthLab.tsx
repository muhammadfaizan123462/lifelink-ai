import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { healthLabApi, plural, Screener } from '../api'
import EmptyState from '../components/EmptyState'
import PageHeader from '../components/PageHeader'

export default function HealthLab() {
  const [screeners, setScreeners] = useState<Screener[]>([])
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)

  useEffect(() => {
    healthLabApi.screeners().then(setScreeners).catch((e) => setError(e instanceof Error ? e.message : 'Failed to load screeners')).finally(() => setLoading(false))
  }, [])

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
          title="AI Health Lab"
          sub={`${plural(screeners.length, 'questionnaire-based health screener')}. Rule-based only — these are not ML models and not diagnoses.`}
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
      ) : screeners.length === 0 && !error ? (
        <EmptyState title="No screeners available" body="Health screeners will appear here." />
      ) : (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {screeners.map((s) => (
            <Link key={s.id} to={`/health-lab/${s.id}`} className="card card-link block no-underline">
              <div className="font-semibold text-gray-900">{s.name}</div>
              <p className="text-sm text-gray-500 mt-1">{s.description || ''}</p>
              <p className="text-xs text-gray-500 mt-2">{(() => { const qc = s.questions_count ?? s.questions?.length; return qc == null ? '? questions' : plural(qc, 'question') })()}</p>
            </Link>
          ))}
        </div>
      )}
    </div>
  )
}
