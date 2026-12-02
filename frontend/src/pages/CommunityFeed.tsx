import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { communityApi, formatDateTime, plural, Community, CommunityGroup, CommunityPost } from '../api'
import EmptyState from '../components/EmptyState'
import { StatusBadge } from '../components/Badge'
import PageHeader from '../components/PageHeader'

const CATEGORIES = [
  '', 'blood_donation', 'general_donations', 'medical_assistance', 'organ_donation_education',
  'healthcare_awareness', 'patient_support', 'volunteer_activities', 'hospital_announcements', 'ai_health_education',
]

/** One feed per kind: /community/blood and /community/organ. Posts are
 * filtered server-side by kind (a kind matches communities of that kind
 * OR "both"), so the blood feed never shows organ-kind posts and vice versa. */
export default function CommunityFeed({ kind }: { kind: 'blood' | 'organ' }) {
  const [posts, setPosts] = useState<CommunityPost[]>([])
  const [trending, setTrending] = useState<CommunityPost[]>([])
  const [community, setCommunity] = useState<Community | null>(null)
  const [groups, setGroups] = useState<CommunityGroup[]>([])
  const [category, setCategory] = useState('')
  const [groupId, setGroupId] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const [loadingTrending, setLoadingTrending] = useState(true)

  const load = async (cat: string, gid: string) => {
    setLoading(true)
    try {
      const params: Record<string, string> = { kind }
      if (cat) params.category = cat
      if (gid) params.group_id = gid
      setPosts(await communityApi.listPosts(params))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load posts')
    } finally {
      setLoading(false)
    }
  }
  useEffect(() => { load(category, groupId) }, [kind, category, groupId])
  useEffect(() => {
    communityApi.trending({ kind }).then(setTrending).catch(() => {}).finally(() => setLoadingTrending(false))
    communityApi.communities()
      .then((list) => setCommunity(list.find((c) => c.kind === kind && !c.city) ?? null))
      .catch(() => {})
    communityApi.groups({ kind }).then(setGroups).catch(() => {})
  }, [kind])

  const title = kind === 'blood' ? 'Blood Community' : 'Organ Community'
  const fallbackDesc = kind === 'blood'
    ? 'Blood donation posts, city communities and groups.'
    : 'Organ donation posts, support groups and verified transplant information.'

  return (
    <div>
      <PageHeader
        title={community?.name ?? title}
        sub={community?.description ?? fallbackDesc}
        actions={<Link to={`/community/new?kind=${kind}`} className="btn btn-primary">Create Post</Link>}
      />
      <div className="card flex gap-3 flex-wrap items-end mb-4">
        <div>
          <label className="label">Category</label>
          <select className="input" value={category} onChange={(e) => setCategory(e.target.value)}>
            {CATEGORIES.map((c) => <option key={c} value={c}>{c === '' ? 'All categories' : c.replace(/_/g, ' ')}</option>)}
          </select>
        </div>
        <div>
          <label className="label">Group</label>
          <select className="input" value={groupId} onChange={(e) => setGroupId(e.target.value)}>
            <option value="">All groups</option>
            {groups.map((g) => <option key={g.id} value={g.id}>{g.name}</option>)}
          </select>
        </div>
        <button className="btn btn-outline" onClick={() => communityApi.trending({ kind }).then(setTrending).catch(() => {})}>Refresh trending</button>
      </div>
      {error && <div className="alert alert-error mb-4">{error}</div>}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="lg:col-span-2 space-y-3">
          {loading ? (
            <div className="space-y-2" role="status" aria-label="Loading"><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
          ) : posts.length === 0 ? (
            <EmptyState title="No posts yet" body="Be the first to share something helpful." action={<Link to={`/community/new?kind=${kind}`} className="btn btn-primary">Create Post</Link>} />
          ) : (
            posts.map((p) => (
              <Link key={p.id} to={`/community/${p.id}`} className="card card-link block no-underline">
                <div className="flex gap-2 items-center flex-wrap">
                  <span className="font-semibold text-gray-900">{p.title}</span>
                  {p.status && p.status !== 'published' && <StatusBadge status={p.status} />}
                  {p.is_verified_campaign && <StatusBadge status="verified campaign" />}
                </div>
                <div className="flex gap-1.5 flex-wrap mt-1">
                  {p.community_name && <span className="chip">{p.community_name}</span>}
                  {p.group_name && <span className="chip">{p.group_name}</span>}
                </div>
                <p className="text-sm text-gray-500 mt-1">{p.category.replace(/_/g, ' ')}</p>
                <p className="text-sm text-gray-700 mt-1 line-clamp-3">{p.body}</p>
                <p className="text-xs text-gray-500 mt-2">
                  {plural(p.likes_count ?? 0, 'like')} · {plural(p.comments_count ?? 0, 'comment')} · {plural(p.shares_count ?? 0, 'share')}{p.created_at ? ` · ${formatDateTime(p.created_at)}` : ''}
                </p>
              </Link>
            ))
          )}
        </div>
        <div>
          <h2 className="font-bold tracking-tight text-gray-900 mb-2">Trending</h2>
          {loadingTrending ? (
            <div className="space-y-2" role="status" aria-label="Loading"><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
          ) : trending.length === 0 ? (
            <p className="text-sm text-gray-500">No trending posts yet.</p>
          ) : (
            <div className="space-y-2">
              {trending.map((p) => (
                <Link key={p.id} to={`/community/${p.id}`} className="card card-link block no-underline text-sm">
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
