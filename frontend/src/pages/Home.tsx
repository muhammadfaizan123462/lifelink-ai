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
    { to: '/community', title: 'Community', desc: 'Posts, campaigns, and volunteers helping each other.' },
    { to: '/health-lab', title: 'AI Health Lab', desc: `${screeners === null ? 'Preliminary health screeners' : `${screeners} preliminary health screeners`} — questionnaire-based, not a diagnosis.` },
    { to: '/marketplace', title: 'Marketplace', desc: 'Donate or request wheelchairs, oxygen, and medical equipment.' },
    { to: '/organ', title: 'Organ Donation', desc: 'Register interest and find authorized referral institutions.' },
    { to: '/chat', title: 'Chat', desc: 'Message donors, hospitals, and organizations directly.' },
  ]

  return (
    <div>
      <div className="bg-red-700 text-white rounded-xl p-8 mb-6">
        <h1 className="text-3xl font-bold">LifeLink AI</h1>
        <p className="mt-2 text-red-100 max-w-2xl">
          Blood donation, hospitals, and community support for Peshawar — connecting donors, patients,
          hospitals, and volunteers in one place.
        </p>
        <div className="mt-4 flex gap-3 flex-wrap">
          <Link to="/blood/request" className="btn bg-white text-red-700 font-semibold">Request Blood</Link>
          <Link to="/blood/register" className="btn bg-teal-600 text-white font-semibold">Become a Donor</Link>
          <Link to="/emergency" className="btn bg-white text-red-700 font-semibold">Emergency Help</Link>
        </div>
        <p className="mt-4 text-xs text-red-200">Listed hospitals and donors are sample data shown for demonstration. LifeLink AI is not an emergency service.</p>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4 mb-6">
        <StatCard label="Open blood requests" value={loadingRequests ? 'Loading...' : openRequests === null ? '—' : openRequests} sub="Live count from the API" />
        <StatCard label="Hospitals listed" value={loadingHospitals ? 'Loading...' : hospitals === null ? '—' : hospitals} sub="Live count from the API" />
        <StatCard label="Health screeners" value={loadingScreeners ? 'Loading...' : screeners === null ? '—' : screeners} sub="Questionnaire-based, preliminary only" />
      </div>

      <h2 className="text-xl font-bold mb-3">What you can do here</h2>
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        {MODULES.map((m) => (
          <Link key={m.to} to={m.to} className="card hover:shadow-md no-underline block">
            <div className="font-semibold text-gray-900">{m.title}</div>
            <p className="text-sm text-gray-500 mt-1">{m.desc}</p>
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
