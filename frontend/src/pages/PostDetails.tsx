import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { communityApi, formatDateTime, plural, CommunityPost, CommunityComment } from '../api'
import { StatusBadge } from '../components/Badge'
import { useAuth } from '../auth'

export default function PostDetails() {
  const { id } = useParams()
  const { user, loading: authLoading } = useAuth()
  const [post, setPost] = useState<(CommunityPost & { comments?: CommunityComment[] }) | null>(null)
  const [comment, setComment] = useState('')
  const [replyTo, setReplyTo] = useState<number | null>(null)
  const [error, setError] = useState('')
  const [msg, setMsg] = useState('')
  const [reportOpen, setReportOpen] = useState(false)
  const [reportReason, setReportReason] = useState('spam')

  const load = async () => {
    if (!id) return
    try {
      setPost(await communityApi.getPost(id))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to load post')
    }
  }
  useEffect(() => { load() }, [id])

  const act = async (fn: () => Promise<unknown>, label: string) => {
    try {
      await fn()
      setMsg(label)
      load()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Action failed')
    }
  }

  const submitComment = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!id) return
    try {
      await communityApi.comment(id, { body: comment, parent_id: replyTo || undefined })
      setComment('')
      setReplyTo(null)
      load()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to comment')
    }
  }

  const submitReport = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!id) return
    await act(() => communityApi.report(id, { reason: reportReason }), 'Report submitted for moderation.')
    setReportOpen(false)
  }

  if (error && !post) return <div className="alert alert-error">{error}</div>
  if (!post) return <div className="card" role="status" aria-label="Loading"><div className="skeleton h-6 w-1/2 mb-3" /><div className="skeleton h-4 w-full mb-2" /><div className="skeleton h-4 w-3/4" /></div>

  const comments = post.comments || []
  const topLevel = comments.filter((c) => !c.parent_id)
  const replies = (pid: number) => comments.filter((c) => c.parent_id === pid)
  const communityFeedLink = post.community_kind === 'blood'
    ? '/community/blood'
    : post.community_kind === 'organ'
      ? '/community/organ'
      : '/community'

  return (
    <div className="max-w-2xl mx-auto">
      <div className="card mb-4">
        <div className="flex gap-2 items-center flex-wrap">
          <h1 className="section-title">{post.title}</h1>
          {post.status && post.status !== 'published' && <StatusBadge status={post.status} />}
        </div>
        {(post.community_name || post.group_name) && (
          <div className="flex gap-1.5 flex-wrap mt-2">
            {post.community_name && (
              <Link to={communityFeedLink} className="chip no-underline">{post.community_name}</Link>
            )}
            {post.group_name && post.group_id && (
              <Link to={`/community/groups/${post.group_id}`} className="chip no-underline">{post.group_name}</Link>
            )}
          </div>
        )}
        <p className="text-sm text-gray-500">{post.category.replace(/_/g, ' ')}{post.created_at ? ` · ${formatDateTime(post.created_at)}` : ''}</p>
        {post.author_id && <p className="text-sm mt-1"><Link to={`/org/${post.author_id}`}>Author profile</Link></p>}
        <p className="text-gray-700 mt-3 whitespace-pre-wrap">{post.body}</p>
        <p className="text-xs text-gray-500 mt-3">{plural(post.likes_count ?? 0, 'like')} · {plural(post.comments_count ?? comments.length, 'comment')} · {plural(post.shares_count ?? 0, 'share')}</p>
        {user && (
          <div className="flex gap-2 flex-wrap mt-3">
            <button className="btn btn-outline btn-sm" onClick={() => act(() => communityApi.like(String(post.id)), 'Liked.')}>Like</button>
            <button className="btn btn-outline btn-sm" onClick={() => act(() => communityApi.share(String(post.id)), 'Shared.')}>Share</button>
            <button className="btn btn-outline btn-sm" onClick={() => act(() => communityApi.save(String(post.id)), 'Saved.')}>Save</button>
            <button className="btn btn-outline btn-sm" onClick={() => act(() => communityApi.followAuthor(String(post.id)), 'Following author.')}>Follow author</button>
            <button className="btn btn-outline btn-sm" onClick={() => setReportOpen(!reportOpen)}>Report</button>
          </div>
        )}
        {reportOpen && (
          <form onSubmit={submitReport} className="mt-3 flex gap-2">
            <select className="input" value={reportReason} onChange={(e) => setReportReason(e.target.value)}>
              <option value="spam">Spam</option>
              <option value="misinformation">Misinformation</option>
              <option value="harassment">Harassment</option>
              <option value="other">Other</option>
            </select>
            <button className="btn btn-primary">Submit report</button>
          </form>
        )}
        {msg && <div className="alert alert-success mt-3">{msg}</div>}
        {error && <div className="alert alert-error mt-3">{error}</div>}
      </div>

      <h2 className="font-bold tracking-tight text-gray-900 mb-2">Comments</h2>
      {authLoading ? (
        <div className="space-y-2 mb-3" role="status" aria-label="Loading"><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
      ) : user ? (
        <form onSubmit={submitComment} className="card mb-3 flex gap-2">
          <input className="input" placeholder={replyTo ? `Replying to comment ${replyTo}…` : 'Write a comment…'} value={comment} onChange={(e) => setComment(e.target.value)} required />
          {replyTo && <button type="button" className="btn btn-outline" onClick={() => setReplyTo(null)}>Cancel reply</button>}
          <button className="btn btn-primary">Post</button>
        </form>
      ) : (
        <p className="text-sm text-gray-500 mb-3"><a href="/login">Log in</a> to comment.</p>
      )}
      <div className="space-y-2">
        {topLevel.length === 0 && <p className="text-sm text-gray-500">No comments yet.</p>}
        {topLevel.map((c) => (
          <div key={c.id} className="card text-sm">
            <div className="font-semibold">{c.author_name || `User ${c.author_id}`}</div>
            <p className="text-gray-700">{c.body}</p>
            <p className="text-xs text-gray-500">{c.created_at ? formatDateTime(c.created_at) : ''}</p>
            {user && <button className="text-xs text-red-700 mt-1" onClick={() => setReplyTo(c.id)}>Reply</button>}
            {replies(c.id).map((r) => (
              <div key={r.id} className="ml-4 mt-2 border-l-2 border-gray-200 pl-3">
                <div className="font-semibold">{r.author_name || `User ${r.author_id}`}</div>
                <p className="text-gray-700">{r.body}</p>
              </div>
            ))}
          </div>
        ))}
      </div>
    </div>
  )
}
