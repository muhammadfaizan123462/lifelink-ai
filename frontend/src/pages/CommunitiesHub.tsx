import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { communityApi, plural, Community, CommunityGroup } from '../api'
import { useAuth } from '../auth'
import PageHeader from '../components/PageHeader'

export default function CommunitiesHub() {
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

  const isAdmin = !!user && (user.role === 'admin' || user.is_admin)

  const load = async () => {
    setLoading(true)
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
      setError(err instanceof Error ? err.message : 'Failed to load communities')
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
      setError(err instanceof Error ? err.message : 'Could not update membership')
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
      setCreateMsg(`Community "${c.name}" created.`)
      setName(''); setCity(''); setDescription(''); setKind('both'); setShowCreate(false)
      load()
    } catch (err) {
      setCreateError(err instanceof Error ? err.message : 'Failed to create community')
    }
  }

  const national = communities.filter((c) => !c.city)
  const cities = communities.filter((c) => c.city)
  const blood = national.find((c) => c.kind === 'blood')
  const organ = national.find((c) => c.kind === 'organ')

  const joinButton = (c: Community) => {
    const isJoined = !!c.is_member
    if (!user) {
      return <Link to="/login" className="btn btn-outline btn-sm">Log in to join</Link>
    }
    return (
      <button
        className="btn btn-outline btn-sm"
        disabled={busyId === c.id}
        onClick={() => toggleJoin(c.id, isJoined)}
      >
        {busyId === c.id ? '…' : isJoined ? 'Joined' : 'Join'}
      </button>
    )
  }

  return (
    <div>
      <PageHeader
        title="Community"
        sub="Join the blood or organ donation community, find your city community, or join a group."
      />
      {error && <div className="alert alert-error mb-4">{error}</div>}
      {createMsg && <div className="alert alert-success mb-4">{createMsg}</div>}
      {loading ? (
        <div className="space-y-2" role="status" aria-label="Loading"><div className="skeleton h-16" /><div className="skeleton h-16" /><div className="skeleton h-16" /></div>
      ) : (
        <>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4 mb-6">
            <Link to="/community/blood" className="card card-link block no-underline">
              <div className="font-semibold text-gray-900 text-lg">Blood Donation Community</div>
              <p className="text-sm text-gray-500 mt-1 leading-relaxed">
                {blood?.description ?? 'Blood donation posts, city communities and groups.'}
              </p>
              <p className="text-xs text-gray-500 mt-2">
                {blood ? `${plural(blood.member_count ?? 0, 'member')} · ${plural(blood.group_count ?? 0, 'group')}` : ''}
              </p>
            </Link>
            <Link to="/community/organ" className="card card-link block no-underline">
              <div className="font-semibold text-gray-900 text-lg">Organ Donation Community</div>
              <p className="text-sm text-gray-500 mt-1 leading-relaxed">
                {organ?.description ?? 'Organ donation posts, support groups and verified transplant information.'}
              </p>
              <p className="text-xs text-gray-500 mt-2">
                {organ ? `${plural(organ.member_count ?? 0, 'member')} · ${plural(organ.group_count ?? 0, 'group')}` : ''}
              </p>
            </Link>
          </div>

          <h2 className="section-title mb-3">City communities</h2>
          {cities.length === 0 ? (
            <p className="text-sm text-gray-500 mb-6">No city communities yet.</p>
          ) : (
            <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
              {cities.map((c) => (
                <div key={c.id} className="card">
                  <div className="flex items-start justify-between gap-2">
                    <div className="font-semibold text-gray-900">{c.name}</div>
                    <span className="chip">blood + organ</span>
                  </div>
                  <p className="text-sm text-gray-500 mt-1">{c.city}</p>
                  <p className="text-xs text-gray-500 mt-1">{plural(c.member_count ?? 0, 'member')} · {plural(c.group_count ?? 0, 'group')}</p>
                  <div className="mt-3">{joinButton(c)}</div>
                </div>
              ))}
            </div>
          )}

          <h2 className="section-title mb-3">Your groups</h2>
          {!user ? (
            <p className="text-sm text-gray-500 mb-6"><Link to="/login">Log in</Link> to see the groups you have joined.</p>
          ) : myGroups.length === 0 ? (
            <p className="text-sm text-gray-500 mb-6">You have not joined any groups yet. Join one from a community feed or create your own.</p>
          ) : (
            <div className="space-y-2 mb-6">
              {myGroups.map((g) => (
                <Link key={g.id} to={`/community/groups/${g.id}`} className="card card-link block no-underline">
                  <span className="font-semibold text-gray-900">{g.name}</span>
                  <span className="text-sm text-gray-500 block">{g.community_name} · {plural(g.member_count ?? 0, 'member')}</span>
                </Link>
              ))}
            </div>
          )}

          {isAdmin && (
            <div className="card">
              <div className="flex items-center justify-between gap-2">
                <h2 className="font-semibold">Create a community</h2>
                <button className="btn btn-outline btn-sm" onClick={() => setShowCreate(!showCreate)}>
                  {showCreate ? 'Cancel' : 'New community'}
                </button>
              </div>
              <p className="text-sm text-gray-500 mt-1">Admin only. The URL slug is made from the name.</p>
              {showCreate && (
                <form onSubmit={createCommunity} className="mt-3 flex flex-col gap-3">
                  {createError && <div className="alert alert-error">{createError}</div>}
                  <div><label className="label">Name</label><input className="input" required value={name} onChange={(e) => setName(e.target.value)} /></div>
                  <div><label className="label">Kind</label>
                    <select className="input" value={kind} onChange={(e) => setKind(e.target.value)}>
                      <option value="blood">Blood</option>
                      <option value="organ">Organ</option>
                      <option value="both">Both (city community)</option>
                    </select>
                  </div>
                  <div><label className="label">City (optional)</label><input className="input" value={city} onChange={(e) => setCity(e.target.value)} /></div>
                  <div><label className="label">Description (optional)</label><textarea className="input" rows={2} value={description} onChange={(e) => setDescription(e.target.value)} /></div>
                  <button className="btn btn-primary">Create community</button>
                </form>
              )}
            </div>
          )}
        </>
      )}
    </div>
  )
}
