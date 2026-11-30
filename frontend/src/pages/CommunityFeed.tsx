import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { communityApi, formatDateTime, plural, CommunityPost } from '../api'
import EmptyState from '../components/EmptyState'
import { StatusBadge } from '../components/Badge'

const CATEGORIES = [
  '', 'blood_donation', 'general_donations', 'medical_assistance', 'organ_donation_education',
  'healthcare_awareness', 'patient_support', 'volunteer_activities', 'hospital_announcements', 'ai_health_education',
]

export default function CommunityFeed() {
  const [posts, setPosts] = useState<CommunityPost[]>([])
  const [trending, setTrending] = useState<CommunityPost[]>([])
  const [category, setCategory] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const [loadingTrending, setLoadingTrending] = useState(true)

  const load = async (cat: string) => {
    setLoading(true)
    try {
      setPosts(await communityApi.listPosts(cat ? { category: cat } : {}))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load posts')
    } finally {
      setLoading(false)
    }
  }
  useEffect(() => { load(category) }, [category])
  useEffect(() => { communityApi.trending().then(setTrending).catch(() => {}).finally(() => setLoadingTrending(false)) }, [])

  return (
    <div>
      <div className="flex justify-between items-center mb-4 flex-wrap gap-2">
        <h1 className="text-2xl font-bold">Community</h1>
        <Link to="/community/new" className="btn btn-primary">Create Post</Link>
      </div>
      <div className="card flex gap-3 flex-wrap items-end mb-4">
        <div>
          <label className="label">Category</label>
          <select className="input" value={category} onChange={(e) => setCategory(e.target.value)}>
            {CATEGORIES.map((c) => <option key={c} value={c}>{c === '' ? 'All categories' : c.replace(/_/g, ' ')}</option>)}
          </select>
        </div>
        <button className="btn btn-outline" onClick={() => communityApi.trending().then(setTrending).catch(() => {})}>Refresh trending</button>
      </div>
      {error && <div className="bg-red-50 text-red-700 text-sm p-2 rounded mb-4">{error}</div>}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="lg:col-span-2 space-y-3">
          {loading ? (
            <p className="text-sm text-gray-500">Loading...</p>
          ) : posts.length === 0 ? (
            <EmptyState title="No posts yet" body="Be the first to share something helpful." action={<Link to="/community/new" className="btn btn-primary">Create Post</Link>} />
          ) : (
            posts.map((p) => (
              <Link key={p.id} to={`/community/${p.id}`} className="card block no-underline">
                <div className="flex gap-2 items-center flex-wrap">
                  <span className="font-semibold text-gray-900">{p.title}</span>
                  {p.status && p.status !== 'published' && <StatusBadge status={p.status} />}
                  {p.is_verified_campaign && <StatusBadge status="verified campaign" />}
                </div>
                <p className="text-sm text-gray-500 mt-1">{p.category.replace(/_/g, ' ')}</p>
                <p className="text-sm text-gray-700 mt-1 line-clamp-3">{p.body}</p>
                <p className="text-xs text-gray-400 mt-2">
                  {plural(p.likes_count ?? 0, 'like')} · {plural(p.comments_count ?? 0, 'comment')} · {plural(p.shares_count ?? 0, 'share')}{p.created_at ? ` · ${formatDateTime(p.created_at)}` : ''}
                </p>
              </Link>
            ))
          )}
        </div>
        <div>
          <h2 className="font-bold mb-2">Trending</h2>
          {loadingTrending ? (
            <p className="text-sm text-gray-500">Loading...</p>
          ) : trending.length === 0 ? (
            <p className="text-sm text-gray-500">No trending posts yet.</p>
          ) : (
            <div className="space-y-2">
              {trending.map((p) => (
                <Link key={p.id} to={`/community/${p.id}`} className="card block no-underline text-sm">
                  <span className="font-semibold text-gray-900">{p.title}</span>
                  <span className="text-gray-500 block">{plural(p.likes_count ?? 0, 'like')}</span>
                </Link>
              ))}
            </div>
          )}
        </div>
      </div>
    </div>
  )
}
