import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import StatCard from '../components/StatCard'
import { bloodApi, healthLabApi, hospitalApi } from '../api'
import { useAuth } from '../auth'

export default function Home() {
  const { user, loading: authLoading } = useAuth()
  const [openRequests, setOpenRequests] = useState<number | null>(null)
  const [hospitals, setHospitals] = useState<number | null>(null)
  const [screeners, setScreeners] = useState<number | null>(null)
  const [loadingRequests, setLoadingRequests] = useState(true)
  const [loadingHospitals, setLoadingHospitals] = useState(true)
  const [loadingScreeners, setLoadingScreeners] = useState(true)

  useEffect(() => {
    bloodApi.listRequests({ status: 'open' }).then((r) => setOpenRequests(r.length)).catch(() => setOpenRequests(null)).finally(() => setLoadingRequests(false))
    hospitalApi.list({}).then((h) => setHospitals(h.length)).catch(() => setHospitals(null)).finally(() => setLoadingHospitals(false))
    healthLabApi.screeners().then((s) => setScreeners(s.length)).catch(() => setScreeners(null)).finally(() => setLoadingScreeners(false))
  }, [])

  const MODULES = [
    { to: '/blood', title: 'Blood Donation', desc: 'Find donors, request blood, and register as a donor.' },
    { to: '/hospitals', title: 'Hospitals', desc: 'Find verified hospitals, blood banks, and supplies near you.' },
    { to: '/emergency', title: 'Emergency Assistance', desc: 'Request urgent help for blood, oxygen, or supplies.' },
    { to: '/community/blood', title: 'Blood Community', desc: 'Blood donation posts, city communities and groups.' },
    { to: '/community/organ', title: 'Organ Community', desc: 'Organ donation posts, support groups and verified transplant information.' },
    { to: '/health-lab', title: 'AI Health Lab', desc: `${screeners === null ? 'Preliminary health screeners' : `${screeners} preliminary health screeners`} — questionnaire-based, not a diagnosis.` },
    { to: '/disease', title: 'Disease Prediction', desc: 'ML disease risk estimates and a symptom checker — preliminary only, not a diagnosis.' },
    { to: '/marketplace', title: 'Marketplace', desc: 'Donate or request wheelchairs, oxygen, and medical equipment.' },
    { to: '/organ', title: 'Organ Donation', desc: 'Register interest and find authorized referral institutions.' },
    { to: '/chat', title: 'Chat', desc: 'Message donors, hospitals, and organizations directly.' },
  ]

  return (
    <div>
      <div className="hero mb-6">
        <div className="eyebrow !text-red-200 mb-2">Peshawar · Blood donation network</div>
        <h1 className="text-3xl sm:text-4xl font-bold tracking-tight">LifeLink AI</h1>
        <p className="hero-sub mt-3 max-w-2xl text-base leading-relaxed">
          Blood donation, hospitals, and community support for Peshawar — connecting donors, patients,
          hospitals, and volunteers in one place.
        </p>
        <div className="mt-6 flex gap-3 flex-wrap">
          <Link to="/blood/request" className="btn btn-light w-full sm:w-auto">Request Blood</Link>
          <Link to="/blood/register" className="btn btn-outline-light w-full sm:w-auto">Become a Donor</Link>
          <Link to="/emergency" className="btn btn-outline-light w-full sm:w-auto">Emergency Help</Link>
        </div>
        <p className="hero-note mt-6 text-xs leading-5">Listed hospitals and donors are sample data shown for demonstration. LifeLink AI is not an emergency service.</p>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 mb-8">
        <StatCard label="Open blood requests" value={openRequests === null ? '—' : openRequests} sub="Live count from the API" loading={loadingRequests} />
        <StatCard label="Hospitals listed" value={hospitals === null ? '—' : hospitals} sub="Live count from the API" loading={loadingHospitals} />
        <StatCard label="Health screeners" value={screeners === null ? '—' : screeners} sub="Questionnaire-based, preliminary only" loading={loadingScreeners} />
      </div>

      <h2 className="section-title mb-4">What you can do here</h2>
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {MODULES.map((m) => (
          <Link key={m.to} to={m.to} className="card card-link block no-underline group">
            <div className="flex items-start justify-between gap-2">
              <div className="font-semibold text-gray-900">{m.title}</div>
              <span className="text-brand-600 transition-transform group-hover:translate-x-0.5" aria-hidden="true">→</span>
            </div>
            <p className="text-sm text-gray-500 mt-1.5 leading-relaxed">{m.desc}</p>
          </Link>
        ))}
      </div>

      {!authLoading && !user && (
        <div className="card mt-6">
          <p className="text-sm text-gray-600">
            Create an account to request blood, donate, chat, and more.{' '}
            <Link to="/register">Register</Link> or <Link to="/login">log in</Link> to continue.
          </p>
        </div>
      )}
    </div>
  )
}
