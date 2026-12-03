import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { communityApi, hospitalApi, formatDateTime, plural, Campaign, Community, CommunityGroup, CommunityPost, Hospital } from '../api'
import Badge from '../components/Badge'
import EmptyState from '../components/EmptyState'
import LoadError from '../components/LoadError'
import PageHeader from '../components/PageHeader'
import { useLang } from '../i18n'

const CATEGORIES = [
  '', 'blood_donation', 'general_donations', 'medical_assistance', 'organ_donation_education',
  'healthcare_awareness', 'patient_support', 'volunteer_activities', 'hospital_announcements', 'ai_health_education',
]

// Quick filter chips, mapped to the category values the API already accepts.
// No new category values are invented here.
const QUICK_FILTERS = [
  { labelKey: 'community.feedChipBloodRequests', value: 'blood_donation' },
  { labelKey: 'community.feedChipDonorAvailability', value: 'general_donations' },
  { labelKey: 'community.feedChipAwareness', value: 'healthcare_awareness' },
  { labelKey: 'community.feedChipEvents', value: 'volunteer_activities' },
  { labelKey: 'community.feedChipEducation', value: 'organ_donation_education' },
]

/** One feed per kind: /community/blood and /community/organ. Posts are
 * filtered server-side by kind (a kind matches communities of that kind
 * OR "both"), so the blood feed never shows organ-kind posts and vice versa. */
export default function CommunityFeed({ kind }: { kind: 'blood' | 'organ' }) {
  const { t } = useLang()
  const [posts, setPosts] = useState<CommunityPost[]>([])
  const [campaigns, setCampaigns] = useState<Campaign[]>([])
  const [hospitals, setHospitals] = useState<Hospital[]>([])
  const [community, setCommunity] = useState<Community | null>(null)
  const [groups, setGroups] = useState<CommunityGroup[]>([])
  const [category, setCategory] = useState('')
  const [groupId, setGroupId] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const [loadingSidebar, setLoadingSidebar] = useState(true)

  const categoryLabel = (c: string) => {
    const key = `community.category.${c}`
    const s = t(key)
    return s === key ? c.replace(/_/g, ' ') : s
  }

  const load = async (cat: string, gid: string) => {
    setLoading(true)
    setError('')
    try {
      const params: Record<string, string> = { kind }
      if (cat) params.category = cat
      if (gid) params.group_id = gid
      setPosts(await communityApi.listPosts(params))
    } catch (err) {
      setError(err instanceof Error ? err.message : t('community.feedLoadFailed'))
    } finally {
      setLoading(false)
    }
  }
  useEffect(() => { load(category, groupId) }, [kind, category, groupId])
  useEffect(() => {
    setLoadingSidebar(true)
    const campaignsP = communityApi.listCampaigns().then(setCampaigns).catch(() => setCampaigns([]))
    const hospitalsP = hospitalApi.list({ verified: 'true' }).then((list) => setHospitals(list.slice(0, 3))).catch(() => setHospitals([]))
    Promise.allSettled([campaignsP, hospitalsP]).then(() => setLoadingSidebar(false))
    communityApi.communities()
      .then((list) => setCommunity(list.find((c) => c.kind === kind && !c.city) ?? null))
      .catch(() => {})
    communityApi.groups({ kind }).then(setGroups).catch(() => {})
  }, [kind])

  const title = kind === 'blood' ? t('community.feedBloodTitle') : t('community.feedOrganTitle')
  const fallbackDesc = kind === 'blood' ? t('community.feedBloodDesc') : t('community.feedOrganDesc')
  const drives = campaigns.filter((c) => c.category === 'blood_donation').slice(0, 3)
  const nearbyCampaigns = campaigns.slice(0, 3)

  const authorName = (p: CommunityPost) =>
    p.author_name ?? (p.author_id ? t('community.feedUserById', { id: p.author_id }) : '')

  return (
    <div>
      <PageHeader
        title={community?.name ?? title}
        sub={community?.description ?? fallbackDesc}
        actions={<Link to={`/community/new?kind=${kind}`} className="btn btn-primary">{t('community.feedCreatePost')}</Link>}
      />
      <div className="card flex gap-3 flex-wrap items-end mb-4">
        <div>
          <label className="label">{t('community.feedCategoryLabel')}</label>
          <select className="input" value={category} onChange={(e) => setCategory(e.target.value)}>
            {CATEGORIES.map((c) => <option key={c} value={c}>{c === '' ? t('community.feedAllCategories') : categoryLabel(c)}</option>)}
          </select>
        </div>
        <div>
          <label className="label">{t('community.feedGroupLabel')}</label>
          <select className="input" value={groupId} onChange={(e) => setGroupId(e.target.value)}>
            <option value="">{t('community.feedAllGroups')}</option>
            {groups.map((g) => <option key={g.id} value={g.id}>{g.name}</option>)}
          </select>
        </div>
      </div>
      <div className="flex gap-2 flex-wrap items-center mb-4">
        <span className="text-sm text-gray-500">{t('community.feedQuickFilters')}:</span>
        <button
          type="button"
          className={`chip-btn ${category === '' ? 'chip-btn-selected' : ''}`}
          aria-pressed={category === ''}
          onClick={() => setCategory('')}
        >
          {t('common.all')}
        </button>
        {QUICK_FILTERS.map((f) => (
          <button
            key={f.value}
            type="button"
            className={`chip-btn ${category === f.value ? 'chip-btn-selected' : ''}`}
            aria-pressed={category === f.value}
            onClick={() => setCategory(category === f.value ? '' : f.value)}
          >
            {t(f.labelKey)}
          </button>
        ))}
      </div>
      {error && <div className="mb-4"><LoadError message={error} onRetry={() => load(category, groupId)} /></div>}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        <div className="lg:col-span-2 space-y-3">
          {loading ? (
            <div className="space-y-2" role="status" aria-label={t('common.loading')}><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
          ) : posts.length === 0 ? (
            <EmptyState title={t('community.feedNoPostsTitle')} body={t('community.feedNoPostsBody')} action={<Link to={`/community/new?kind=${kind}`} className="btn btn-primary">{t('community.feedCreatePost')}</Link>} />
          ) : (
            posts.map((p) => (
              <article key={p.id} className={`card ${p.status === 'under_review' ? 'post-under-review' : ''}`}>
                {p.status === 'under_review' && (
                  <div className="moderation-warning mb-3" role="alert">
                    {t('community.feedModerationWarning')}
                  </div>
                )}
                <div className="flex gap-2 items-center flex-wrap">
                  <Link to={`/community/${p.id}`} className="font-semibold text-gray-900 no-underline">{p.title}</Link>
                  {p.status && p.status !== 'published' && <span className="chip">{p.status.replace(/_/g, ' ')}</span>}
                  {p.is_verified_campaign && <Badge tone="green">{t('community.feedVerifiedCampaign')}</Badge>}
                </div>
                <div className="flex gap-1.5 flex-wrap mt-1">
                  {p.community_name && <span className="chip">{p.community_name}</span>}
                  {p.group_name && <span className="chip">{p.group_name}</span>}
                </div>
                {authorName(p) && <p className="text-sm text-gray-700 mt-2">{authorName(p)}{p.author_is_verified && <span className="ml-2"><Badge tone="green">{t('phase2.community.verifiedVolunteer')}</Badge></span>}</p>}
                <p className="text-sm text-gray-500 mt-1">{categoryLabel(p.category)}</p>
                <p className="text-sm text-gray-700 mt-1 line-clamp-3">{p.body}</p>
                <p className="text-xs text-gray-500 mt-2">
                  {plural(p.likes_count ?? 0, t('common.like'), t('common.likes'))} · {plural(p.comments_count ?? 0, t('common.comment'), t('common.comments'))} · {plural(p.shares_count ?? 0, t('common.share'), t('common.shares'))}{p.created_at ? ` · ${formatDateTime(p.created_at)}` : ''}
                </p>
                <p className="text-xs mt-2">
                  <Link to={`/community/${p.id}`}>{t('community.detailsReport')}</Link>
                </p>
              </article>
            ))
          )}
        </div>
        <div className="space-y-4">
          <div className="card">
            <h2 className="font-bold tracking-tight text-gray-900 mb-2">{t('community.feedCampaignsTitle')}</h2>
            {loadingSidebar ? (
              <div className="space-y-2" role="status" aria-label={t('common.loading')}><div className="skeleton h-10" /><div className="skeleton h-10" /></div>
            ) : nearbyCampaigns.length === 0 ? (
              <p className="text-sm text-gray-500">{t('community.feedCampaignsEmpty')}</p>
            ) : (
              <ul className="space-y-2 text-sm">
                {nearbyCampaigns.map((c) => (
                  <li key={c.id}>
                    <Link to="/campaigns" className="font-semibold text-gray-900 no-underline">{c.title}</Link>
                    {c.city && <span className="text-gray-500 block">{c.city}</span>}
                  </li>
                ))}
              </ul>
            )}
            <p className="text-xs mt-3"><Link to="/campaigns">{t('community.feedViewAllCampaigns')}</Link></p>
          </div>
          <div className="card">
            <h2 className="font-bold tracking-tight text-gray-900 mb-2">{t('community.feedHospitalsTitle')}</h2>
            {loadingSidebar ? (
              <div className="space-y-2" role="status" aria-label={t('common.loading')}><div className="skeleton h-10" /><div className="skeleton h-10" /></div>
            ) : hospitals.length === 0 ? (
              <p className="text-sm text-gray-500">{t('community.feedHospitalsEmpty')}</p>
            ) : (
              <ul className="space-y-2 text-sm">
                {hospitals.map((h) => (
                  <li key={h.id}>
                    <Link to={`/hospitals/${h.id}`} className="font-semibold text-gray-900 no-underline">{h.name}</Link>
                    <span className="text-gray-500 block">{h.city}</span>
                  </li>
                ))}
              </ul>
            )}
            <p className="text-xs mt-3"><Link to="/hospitals">{t('community.feedViewAllHospitals')}</Link></p>
          </div>
          <div className="card">
            <h2 className="font-bold tracking-tight text-gray-900 mb-2">{t('community.feedDrivesTitle')}</h2>
            {loadingSidebar ? (
              <div className="space-y-2" role="status" aria-label={t('common.loading')}><div className="skeleton h-10" /><div className="skeleton h-10" /></div>
            ) : drives.length === 0 ? (
              <p className="text-sm text-gray-500">{t('community.feedDrivesEmpty')}</p>
            ) : (
              <ul className="space-y-2 text-sm">
                {drives.map((c) => (
                  <li key={c.id}>
                    <Link to="/campaigns" className="font-semibold text-gray-900 no-underline">{c.title}</Link>
                    {c.city && <span className="text-gray-500 block">{c.city}</span>}
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
