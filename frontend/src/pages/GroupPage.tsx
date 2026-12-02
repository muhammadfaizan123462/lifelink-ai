import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { communityApi, formatDateTime, plural, CommunityGroup, CommunityPost } from '../api'
import { useAuth } from '../auth'
import PageHeader from '../components/PageHeader'

export default function GroupPage() {
  const { id } = useParams()
  const { user } = useAuth()
  const [group, setGroup] = useState<CommunityGroup | null>(null)
  const [posts, setPosts] = useState<CommunityPost[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const load = async () => {
    if (!id) return
    setLoading(true)
    try {
      setGroup(await communityApi.getGroup(id))
      setPosts(await communityApi.listPosts({ group_id: id }))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load group')
    } finally {
      setLoading(false)
    }
  }
  useEffect(() => { load() }, [id])

  const toggleJoin = async () => {
    if (!id || !group) return
    setBusy(true)
    try {
      if (group.is_member) await communityApi.leaveGroup(id)
      else await communityApi.joinGroup(id)
      load()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Could not update membership')
    } finally {
      setBusy(false)
    }
  }

  if (loading) return <div className="space-y-2" role="status" aria-label="Loading"><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
  if (error && !group) return <div className="alert alert-error">{error}</div>
  if (!group) return <div className="alert alert-error">Group not found.</div>

  return (
    <div>
      <PageHeader
        title={group.name}
        sub={`${group.community_name ?? ''}${group.description ? ` — ${group.description}` : ''}`}
        actions={
          user ? (
            <button className="btn btn-primary" disabled={busy} onClick={toggleJoin}>
              {group.is_member ? 'Leave group' : 'Join group'}
            </button>
          ) : (
            <Link to="/login" className="btn btn-primary">Log in to join</Link>
          )
        }
      />
      {error && <div className="alert alert-error mb-4">{error}</div>}
      <p className="text-sm text-gray-500 mb-4">
        {plural(group.member_count ?? 0, 'member')}
        {group.community_name && <> · Community: <Link to="/community">{group.community_name}</Link></>}
      </p>
      <div className="mb-4">
        <Link to={`/community/new?group=${group.id}`} className="btn btn-outline">Create a post in this group</Link>
      </div>
      <div className="space-y-3">
        {posts.length === 0 ? (
          <p className="text-sm text-gray-500">No posts in this group yet.</p>
        ) : (
          posts.map((p) => (
            <Link key={p.id} to={`/community/${p.id}`} className="card card-link block no-underline">
              <span className="font-semibold text-gray-900">{p.title}</span>
              <p className="text-sm text-gray-500 mt-1">{p.category.replace(/_/g, ' ')}</p>
              <p className="text-sm text-gray-700 mt-1 line-clamp-3">{p.body}</p>
              <p className="text-xs text-gray-500 mt-2">
                {plural(p.likes_count ?? 0, 'like')} · {plural(p.comments_count ?? 0, 'comment')} · {plural(p.shares_count ?? 0, 'share')}{p.created_at ? ` · ${formatDateTime(p.created_at)}` : ''}
              </p>
            </Link>
          ))
        )}
      </div>
    </div>
  )
}
