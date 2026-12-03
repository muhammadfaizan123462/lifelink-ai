import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { communityApi, formatDateTime, plural, CommunityPost, CommunityComment } from '../api'
import Badge from '../components/Badge'
import LoadError from '../components/LoadError'
import { StatusBadge } from '../components/Badge'
import { useAuth } from '../auth'
import { useLang } from '../i18n'

export default function PostDetails() {
  const { t } = useLang()
  const { id } = useParams()
  const { user, loading: authLoading } = useAuth()
  const [post, setPost] = useState<(CommunityPost & { comments?: CommunityComment[] }) | null>(null)
  const [comment, setComment] = useState('')
  const [replyTo, setReplyTo] = useState<number | null>(null)
  const [error, setError] = useState('')
  const [msg, setMsg] = useState('')
  const [reportOpen, setReportOpen] = useState(false)
  const [reportReason, setReportReason] = useState('spam')

  const categoryLabel = (c: string) => {
    const key = `community.category.${c}`
    const s = t(key)
    return s === key ? c.replace(/_/g, ' ') : s
  }

  const load = async () => {
    if (!id) return
    try {
      setPost(await communityApi.getPost(id))
    } catch (err) {
      setError(err instanceof Error ? err.message : t('community.detailsLoadFailed'))
    }
  }
  useEffect(() => { load() }, [id])

  const act = async (fn: () => Promise<unknown>, label: string) => {
    try {
      await fn()
      setMsg(label)
      load()
    } catch (err) {
      setError(err instanceof Error ? err.message : t('community.detailsActionFailed'))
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
      setError(err instanceof Error ? err.message : t('community.detailsCommentFailed'))
    }
  }

  const submitReport = async (e: React.FormEvent) => {
    e.preventDefault()
    if (!id) return
    await act(() => communityApi.report(id, { reason: reportReason }), t('community.detailsReportSubmitted'))
    setReportOpen(false)
  }

  if (error && !post) return <LoadError message={error} onRetry={load} />
  if (!post) return <div className="card" role="status" aria-label={t('common.loading')}><div className="skeleton h-6 w-1/2 mb-3" /><div className="skeleton h-4 w-full mb-2" /><div className="skeleton h-4 w-3/4" /></div>

  const comments = post.comments || []
  const topLevel = comments.filter((c) => !c.parent_id)
  const replies = (pid: number) => comments.filter((c) => c.parent_id === pid)
  const communityFeedLink = post.community_kind === 'blood'
    ? '/community/blood'
    : post.community_kind === 'organ'
      ? '/community/organ'
      : '/community'
  const authorName = post.author_name ?? (post.author_id ? t('community.feedUserById', { id: post.author_id }) : '')

  return (
    <div className="max-w-2xl mx-auto">
      <div className={`card mb-4 ${post.status === 'under_review' ? 'post-under-review' : ''}`}>
        {post.status === 'under_review' && (
          <div className="moderation-warning mb-3" role="alert">
            {t('community.feedModerationWarning')}
          </div>
        )}
        <div className="flex gap-2 items-center flex-wrap">
          <h1 className="section-title">{post.title}</h1>
          {post.status && post.status !== 'published' && <StatusBadge status={post.status} />}
          {post.is_verified_campaign && <Badge tone="green">{t('community.feedVerifiedCampaign')}</Badge>}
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
        <p className="text-sm text-gray-500">{categoryLabel(post.category)}{post.created_at ? ` · ${formatDateTime(post.created_at)}` : ''}</p>
        {authorName && <p className="text-sm font-semibold mt-1">{authorName}{post.author_is_verified && <span className="ml-2"><Badge tone="green">{t('phase2.community.verifiedVolunteer')}</Badge></span>}</p>}
        {post.author_id && <p className="text-sm mt-1"><Link to={`/org/${post.author_id}`}>{t('community.detailsAuthorProfile')}</Link></p>}
        <p className="text-gray-700 mt-3 whitespace-pre-wrap">{post.body}</p>
        <p className="text-xs text-gray-500 mt-3">{plural(post.likes_count ?? 0, t('common.like'), t('common.likes'))} · {plural(post.comments_count ?? comments.length, t('common.comment'), t('common.comments'))} · {plural(post.shares_count ?? 0, t('common.share'), t('common.shares'))}</p>
        {user && (
          <div className="flex gap-2 flex-wrap mt-3">
            <button className="btn btn-outline btn-sm" onClick={() => act(() => communityApi.like(String(post.id)), t('community.detailsLiked'))}>{t('community.detailsLike')}</button>
            <button className="btn btn-outline btn-sm" onClick={() => act(() => communityApi.share(String(post.id)), t('community.detailsShared'))}>{t('community.detailsShare')}</button>
            <button className="btn btn-outline btn-sm" onClick={() => act(() => communityApi.save(String(post.id)), t('community.detailsSaved'))}>{t('community.detailsSave')}</button>
            <button className="btn btn-outline btn-sm" onClick={() => act(() => communityApi.followAuthor(String(post.id)), t('community.detailsFollowingAuthor'))}>{t('community.detailsFollowAuthor')}</button>
            <button className="btn btn-outline btn-sm" onClick={() => setReportOpen(!reportOpen)}>{t('community.detailsReport')}</button>
          </div>
        )}
        {reportOpen && (
          <form onSubmit={submitReport} className="mt-3 flex gap-2">
            <select className="input" value={reportReason} onChange={(e) => setReportReason(e.target.value)}>
              <option value="spam">{t('community.detailsReportSpam')}</option>
              <option value="misinformation">{t('community.detailsReportMisinformation')}</option>
              <option value="harassment">{t('community.detailsReportHarassment')}</option>
              <option value="other">{t('community.detailsReportOther')}</option>
            </select>
            <button className="btn btn-primary">{t('community.detailsSubmitReport')}</button>
          </form>
        )}
        {msg && <div className="alert alert-success mt-3">{msg}</div>}
        {error && <div className="alert alert-error mt-3">{error}</div>}
      </div>

      <h2 className="font-bold tracking-tight text-gray-900 mb-2">{t('community.detailsComments')}</h2>
      {authLoading ? (
        <div className="space-y-2 mb-3" role="status" aria-label={t('common.loading')}><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
      ) : user ? (
        <form onSubmit={submitComment} className="card mb-3 flex gap-2">
          <input className="input" placeholder={replyTo ? t('community.detailsReplyTo', { id: replyTo }) : t('community.detailsWriteComment')} value={comment} onChange={(e) => setComment(e.target.value)} required />
          {replyTo && <button type="button" className="btn btn-outline" onClick={() => setReplyTo(null)}>{t('community.detailsCancelReply')}</button>}
          <button className="btn btn-primary">{t('community.detailsPostComment')}</button>
        </form>
      ) : (
        <p className="text-sm text-gray-500 mb-3"><a href="/login">{t('community.detailsLoginLink')}</a> {t('community.detailsLoginToCommentRest')}</p>
      )}
      <div className="space-y-2">
        {topLevel.length === 0 && <p className="text-sm text-gray-500">{t('community.detailsNoComments')}</p>}
        {topLevel.map((c) => (
          <div key={c.id} className="card text-sm">
            <div className="font-semibold">{c.author_name || (c.author_id ? t('community.feedUserById', { id: c.author_id }) : '')}</div>
            <p className="text-gray-700">{c.body}</p>
            <p className="text-xs text-gray-500">{c.created_at ? formatDateTime(c.created_at) : ''}</p>
            {user && <button className="text-xs text-red-700 mt-1" onClick={() => setReplyTo(c.id)}>{t('community.detailsReply')}</button>}
            {replies(c.id).map((r) => (
              <div key={r.id} className="ml-4 mt-2 border-l-2 border-gray-200 pl-3">
                <div className="font-semibold">{r.author_name || (r.author_id ? t('community.feedUserById', { id: r.author_id }) : '')}</div>
                <p className="text-gray-700">{r.body}</p>
              </div>
            ))}
          </div>
        ))}
      </div>
    </div>
  )
}
