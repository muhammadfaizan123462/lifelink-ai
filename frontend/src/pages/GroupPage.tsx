import { useEffect, useState } from 'react'
import { Link, useParams } from 'react-router-dom'
import { communityApi, formatDateTime, plural, CommunityGroup, CommunityPost } from '../api'
import { useAuth } from '../auth'
import LoadError from '../components/LoadError'
import PageHeader from '../components/PageHeader'
import { useLang } from '../i18n'

export default function GroupPage() {
  const { t } = useLang()
  const { id } = useParams()
  const { user } = useAuth()
  const [group, setGroup] = useState<CommunityGroup | null>(null)
  const [posts, setPosts] = useState<CommunityPost[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)

  const categoryLabel = (c: string) => {
    const key = `community.category.${c}`
    const s = t(key)
    return s === key ? c.replace(/_/g, ' ') : s
  }

  const load = async () => {
    if (!id) return
    setLoading(true)
    try {
      setGroup(await communityApi.getGroup(id))
      setPosts(await communityApi.listPosts({ group_id: id }))
    } catch (err) {
      setError(err instanceof Error ? err.message : t('community.groupLoadFailed'))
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
      setError(err instanceof Error ? err.message : t('community.groupJoinFailed'))
    } finally {
      setBusy(false)
    }
  }

  if (loading) return <div className="space-y-2" role="status" aria-label={t('common.loading')}><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
  if (error && !group) return <LoadError message={error} onRetry={load} />
  if (!group) return <div className="alert alert-error">{t('community.groupNotFound')}</div>

  return (
    <div>
      <PageHeader
        title={group.name}
        sub={`${group.community_name ?? ''}${group.description ? ` — ${group.description}` : ''}`}
        actions={
          user ? (
            <button className="btn btn-primary" disabled={busy} onClick={toggleJoin}>
              {group.is_member ? t('community.groupLeave') : t('community.groupJoin')}
            </button>
          ) : (
            <Link to="/login" className="btn btn-primary">{t('community.groupLoginToJoin')}</Link>
          )
        }
      />
      {error && <div className="alert alert-error mb-4">{error}</div>}
      <p className="text-sm text-gray-500 mb-4">
        {t('community.groupMemberCount', { count: group.member_count ?? 0 })}
        {group.community_name && <> · {t('community.groupCommunityLabel')} <Link to="/community">{group.community_name}</Link></>}
      </p>
      <div className="mb-4">
        <Link to={`/community/new?group=${group.id}`} className="btn btn-outline">{t('community.groupCreatePost')}</Link>
      </div>
      <div className="space-y-3">
        {posts.length === 0 ? (
          <p className="text-sm text-gray-500">{t('community.groupNoPosts')}</p>
        ) : (
          posts.map((p) => (
            <article key={p.id} className={`card ${p.status === 'under_review' ? 'post-under-review' : ''}`}>
              {p.status === 'under_review' && (
                <div className="moderation-warning mb-3" role="alert">
                  {t('community.feedModerationWarning')}
                </div>
              )}
              <Link to={`/community/${p.id}`} className="font-semibold text-gray-900 no-underline">{p.title}</Link>
              <p className="text-sm text-gray-500 mt-1">{categoryLabel(p.category)}</p>
              <p className="text-sm text-gray-700 mt-1 line-clamp-3">{p.body}</p>
              <p className="text-xs text-gray-500 mt-2">
                {plural(p.likes_count ?? 0, t('common.like'), t('common.likes'))} · {plural(p.comments_count ?? 0, t('common.comment'), t('common.comments'))} · {plural(p.shares_count ?? 0, t('common.share'), t('common.shares'))}{p.created_at ? ` · ${formatDateTime(p.created_at)}` : ''}
              </p>
            </article>
          ))
        )}
      </div>
    </div>
  )
}
