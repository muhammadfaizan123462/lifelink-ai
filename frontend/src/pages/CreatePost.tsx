import { useEffect, useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { communityApi, Community, CommunityGroup } from '../api'
import { useAuth } from '../auth'

const CATEGORIES = [
  'blood_donation', 'general_donations', 'medical_assistance', 'organ_donation_education',
  'healthcare_awareness', 'patient_support', 'volunteer_activities', 'hospital_announcements', 'ai_health_education',
]

export default function CreatePost() {
  const { user, loading: authLoading } = useAuth()
  const navigate = useNavigate()
  const [params] = useSearchParams()
  const [title, setTitle] = useState('')
  const [body, setBody] = useState('')
  const [category, setCategory] = useState(CATEGORIES[0])
  const [communities, setCommunities] = useState<Community[]>([])
  const [communityId, setCommunityId] = useState('')
  const [groups, setGroups] = useState<CommunityGroup[]>([])
  const [groupId, setGroupId] = useState('')
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  // Default community: ?group= wins (the group's community), then
  // ?community=, then ?kind= (the national community of that kind),
  // then the Blood Donation community.
  useEffect(() => {
    communityApi.communities().then((list) => {
      setCommunities(list)
      const kindParam = params.get('kind')
      const communityParam = params.get('community')
      const groupParam = params.get('group')
      if (groupParam) {
        communityApi.getGroup(groupParam).then((g) => {
          setCommunityId(String(g.community_id))
          setGroupId(String(g.id))
        }).catch(() => {})
      } else if (communityParam && list.some((c) => String(c.id) === communityParam)) {
        setCommunityId(communityParam)
      } else if (kindParam) {
        const national = list.find((c) => c.kind === kindParam && !c.city)
        if (national) setCommunityId(String(national.id))
      } else {
        const blood = list.find((c) => c.slug === 'blood-donation')
        if (blood) setCommunityId(String(blood.id))
      }
    }).catch(() => {})
  }, [])

  useEffect(() => {
    if (!communityId) { setGroups([]); return }
    communityApi.groups({ community_id: communityId }).then(setGroups).catch(() => setGroups([]))
  }, [communityId])

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setBusy(true)
    try {
      const post = await communityApi.createPost({
        title, body, category,
        community_id: communityId ? Number(communityId) : undefined,
        group_id: groupId ? Number(groupId) : undefined,
      })
      navigate(`/community/${post.id}`)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to create post')
    } finally {
      setBusy(false)
    }
  }

  if (authLoading) return <div className="space-y-2" role="status" aria-label="Loading"><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
  if (!user) return <p className="text-sm text-gray-600">Please <a href="/login">log in</a> to create a post.</p>

  return (
    <div className="max-w-lg mx-auto">
      <h1 className="page-title mb-4">Create a Post</h1>
      <p className="alert alert-info mb-3">Posts that make medical claims (doctor, cure, guarantee, treatment) are automatically held for review.</p>
      <form onSubmit={submit} className="card flex flex-col gap-3">
        {error && <div className="alert alert-error">{error}</div>}
        <div><label className="label">Title</label><input className="input" required value={title} onChange={(e) => setTitle(e.target.value)} /></div>
        <div><label className="label">Community</label>
          <select className="input" value={communityId} onChange={(e) => { setCommunityId(e.target.value); setGroupId('') }}>
            {communities.map((c) => <option key={c.id} value={c.id}>{c.name}{c.city ? ` — ${c.city}` : ''}</option>)}
          </select>
        </div>
        <div><label className="label">Group (optional)</label>
          <select className="input" value={groupId} onChange={(e) => setGroupId(e.target.value)}>
            <option value="">No group — post to the community</option>
            {groups.map((g) => <option key={g.id} value={g.id}>{g.name}</option>)}
          </select>
        </div>
        <div><label className="label">Category</label>
          <select className="input" value={category} onChange={(e) => setCategory(e.target.value)}>
            {CATEGORIES.map((c) => <option key={c} value={c}>{c.replace(/_/g, ' ')}</option>)}
          </select>
        </div>
        <div><label className="label">Body</label><textarea className="input" rows={6} required value={body} onChange={(e) => setBody(e.target.value)} /></div>
        <button className="btn btn-primary" disabled={busy}>{busy ? 'Posting…' : 'Publish post'}</button>
      </form>
    </div>
  )
}
