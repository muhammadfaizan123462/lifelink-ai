import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { communityApi, Community, CommunityGroup } from '../api'
import { useAuth } from '../auth'
import LoadError from '../components/LoadError'
import PageHeader from '../components/PageHeader'
import { useLang } from '../i18n'

export default function CommunitiesHub() {
  const { t } = useLang()
  const { user } = useAuth()
  const [communities, setCommunities] = useState<Community[]>([])
  const [myGroups, setMyGroups] = useState<CommunityGroup[]>([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [busyId, setBusyId] = useState<number | null>(null)
  const [showCreate, setShowCreate] = useState(false)
  const [name, setName] = useState('')
  const [kind, setKind] = useState('both')
  const [city, setCity] = useState('')
  const [description, setDescription] = useState('')
  const [createError, setCreateError] = useState('')
  const [createMsg, setCreateMsg] = useState('')
  const [citySearch, setCitySearch] = useState('')
  const [selectedCity, setSelectedCity] = useState('')

  const isAdmin = !!user && (user.role === 'admin' || user.is_admin)

  const load = async () => {
    setLoading(true)
    setError('')
    try {
      const list = await communityApi.communities()
      setCommunities(list)
      if (user) {
        // is_member is only returned for the signed-in user; the groups
        // list carries it, so "Your groups" is the member subset.
        const groups = await communityApi.groups()
        setMyGroups(groups.filter((g) => g.is_member))
      } else {
        setMyGroups([])
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : t('community.hubLoadFailed'))
    } finally {
      setLoading(false)
    }
  }
  useEffect(() => { load() }, [user?.id])

  const toggleJoin = async (id: number, isJoined: boolean) => {
    if (!user) return
    setBusyId(id)
    try {
      if (isJoined) await communityApi.leaveCommunity(id)
      else await communityApi.joinCommunity(id)
      const list = await communityApi.communities()
      setCommunities(list)
    } catch (err) {
      setError(err instanceof Error ? err.message : t('community.hubJoinFailed'))
    } finally {
      setBusyId(null)
    }
  }

  const createCommunity = async (e: React.FormEvent) => {
    e.preventDefault()
    setCreateError('')
    setCreateMsg('')
    try {
      const c = await communityApi.createCommunity({
        name, kind, city: city || undefined, description: description || undefined,
      })
      setCreateMsg(t('community.hubCreated', { name: c.name }))
      setName(''); setCity(''); setDescription(''); setKind('both'); setShowCreate(false)
      load()
    } catch (err) {
      setCreateError(err instanceof Error ? err.message : t('community.hubCreateFailed'))
    }
  }

  const national = communities.filter((c) => !c.city)
  const cities = communities.filter((c) => c.city)
  const blood = national.find((c) => c.kind === 'blood')
  const organ = national.find((c) => c.kind === 'organ')

  // City selection: a search input plus a chip row; both filter the city list.
  const cityNames = [...new Set(cities.map((c) => c.city ?? ''))].filter(Boolean).sort()
  const query = citySearch.trim().toLowerCase()
  const visibleCities = cities.filter((c) => {
    if (selectedCity && c.city !== selectedCity) return false
    if (!query) return true
    return (c.name ?? '').toLowerCase().includes(query) || (c.city ?? '').toLowerCase().includes(query)
  })

  const countsLine = (c: Community) =>
    `${t('community.hubMemberCount', { count: c.member_count ?? 0 })} · ${t('community.hubGroupCount', { count: c.group_count ?? 0 })}`

  const joinButton = (c: Community) => {
    const isJoined = !!c.is_member
    if (!user) {
      return <Link to="/login" className="btn btn-outline btn-sm">{t('community.hubLoginToJoin')}</Link>
    }
    return (
      <button
        className="btn btn-outline btn-sm"
        disabled={busyId === c.id}
        onClick={() => toggleJoin(c.id, isJoined)}
      >
        {busyId === c.id ? '…' : isJoined ? t('community.hubJoined') : t('community.hubJoin')}
      </button>
    )
  }

  return (
    <div>
      <PageHeader
        title={t('community.hubTitle')}
        sub={t('community.hubSub')}
      />
      {error && <div className="mb-4"><LoadError message={error} onRetry={load} /></div>}
      {createMsg && <div className="alert alert-success mb-4">{createMsg}</div>}
      {loading ? (
        <div className="space-y-2" role="status" aria-label={t('common.loading')}><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
      ) : (
        <>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-6">
            <Link to="/community/blood" className="card card-link block no-underline identity-blood">
              <div className="font-semibold text-gray-900 text-lg">{t('community.hubBloodTitle')}</div>
              <p className="text-sm text-gray-500 mt-1 leading-relaxed">
                {blood?.description ?? t('community.hubBloodDesc')}
              </p>
              <p className="text-xs text-gray-500 mt-2">
                {blood ? countsLine(blood) : ''}
              </p>
            </Link>
            <Link to="/community/organ" className="card card-link block no-underline identity-organ">
              <div className="font-semibold text-lg identity-title">{t('community.hubOrganTitle')}</div>
              <p className="text-sm text-gray-500 mt-1 leading-relaxed">
                {organ?.description ?? t('community.hubOrganDesc')}
              </p>
              <p className="text-xs text-gray-500 mt-2">
                {organ ? countsLine(organ) : ''}
              </p>
            </Link>
          </div>

          <h2 className="section-title mb-3">{t('community.hubCitiesTitle')}</h2>
          {cities.length === 0 ? (
            <p className="text-sm text-gray-500 mb-6">{t('community.hubNoCities')}</p>
          ) : (
            <>
              <div className="card mb-4">
                <label className="label" htmlFor="city-search">{t('community.hubCitySearchLabel')}</label>
                <input
                  id="city-search"
                  className="input"
                  type="search"
                  placeholder={t('community.hubCitySearchPlaceholder')}
                  value={citySearch}
                  onChange={(e) => setCitySearch(e.target.value)}
                />
                <div className="flex gap-2 flex-wrap mt-3">
                  <button
                    type="button"
                    className={`chip-btn ${selectedCity === '' ? 'chip-btn-selected' : ''}`}
                    aria-pressed={selectedCity === ''}
                    onClick={() => setSelectedCity('')}
                  >
                    {t('common.all')}
                  </button>
                  {cityNames.map((cityName) => (
                    <button
                      key={cityName}
                      type="button"
                      className={`chip-btn ${selectedCity === cityName ? 'chip-btn-selected' : ''}`}
                      aria-pressed={selectedCity === cityName}
                      onClick={() => setSelectedCity(selectedCity === cityName ? '' : cityName)}
                    >
                      {cityName}
                    </button>
                  ))}
                </div>
              </div>
              {visibleCities.length === 0 ? (
                <p className="text-sm text-gray-500 mb-6">{t('community.hubNoCitiesMatch')}</p>
              ) : (
                <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
                  {visibleCities.map((c) => (
                    <div key={c.id} className="card">
                      <div className="flex items-start justify-between gap-2">
                        <div className="font-semibold text-gray-900">{c.name}</div>
                        <span className="chip">{t('community.hubBothKinds')}</span>
                      </div>
                      <p className="text-sm text-gray-500 mt-1">{c.city}</p>
                      {(c.member_count ?? 0) === 0 ? (
                        <p className="text-xs text-gray-500 mt-1">{t('community.hubBeFirst', { city: c.city ?? c.name })}</p>
                      ) : (
                        <p className="text-xs text-gray-500 mt-1">{countsLine(c)}</p>
                      )}
                      <div className="mt-3">{joinButton(c)}</div>
                    </div>
                  ))}
                </div>
              )}
            </>
          )}

          <h2 className="section-title mb-3">{t('community.hubYourGroups')}</h2>
          {!user ? (
            <p className="text-sm text-gray-500 mb-6"><Link to="/login">{t('community.hubLoginLink')}</Link> {t('community.hubLoginGroupsRest')}</p>
          ) : myGroups.length === 0 ? (
            <p className="text-sm text-gray-500 mb-6">{t('community.hubNoGroups')}</p>
          ) : (
            <div className="space-y-2 mb-6">
              {myGroups.map((g) => (
                <Link key={g.id} to={`/community/groups/${g.id}`} className="card card-link block no-underline">
                  <span className="font-semibold text-gray-900">{g.name}</span>
                  <span className="text-sm text-gray-500 block">{g.community_name} · {t('community.hubMemberCount', { count: g.member_count ?? 0 })}</span>
                </Link>
              ))}
            </div>
          )}

          {isAdmin && (
            <div className="card">
              <div className="flex items-center justify-between gap-2">
                <h2 className="font-semibold">{t('community.hubCreateTitle')}</h2>
                <button className="btn btn-outline btn-sm" onClick={() => setShowCreate(!showCreate)}>
                  {showCreate ? t('common.cancel') : t('community.hubNewCommunity')}
                </button>
              </div>
              <p className="text-sm text-gray-500 mt-1">{t('community.hubCreateAdminNote')}</p>
              {showCreate && (
                <form onSubmit={createCommunity} className="mt-3 flex flex-col gap-3">
                  {createError && <div className="alert alert-error">{createError}</div>}
                  <div><label className="label">{t('community.hubNameLabel')}</label><input className="input" required value={name} onChange={(e) => setName(e.target.value)} /></div>
                  <div><label className="label">{t('community.hubKindLabel')}</label>
                    <select className="input" value={kind} onChange={(e) => setKind(e.target.value)}>
                      <option value="blood">{t('community.hubKindBlood')}</option>
                      <option value="organ">{t('community.hubKindOrgan')}</option>
                      <option value="both">{t('community.hubKindBoth')}</option>
                    </select>
                  </div>
                  <div><label className="label">{t('community.hubCityLabel')}</label><input className="input" value={city} onChange={(e) => setCity(e.target.value)} /></div>
                  <div><label className="label">{t('community.hubDescLabel')}</label><textarea className="input" rows={2} value={description} onChange={(e) => setDescription(e.target.value)} /></div>
                  <button className="btn btn-primary">{t('community.hubCreateButton')}</button>
                </form>
              )}
            </div>
          )}
        </>
      )}
    </div>
  )
}
