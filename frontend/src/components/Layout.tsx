import { useEffect, useRef, useState } from 'react'
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom'
import { useAuth } from '../auth'
import { getToken, notificationApi, AppNotification } from '../api'

const NAV = [
  { to: '/', label: 'Home' },
  { to: '/blood', label: 'Blood' },
  { to: '/hospitals', label: 'Hospitals' },
  { to: '/emergency', label: 'Emergency' },
  { to: '/community', label: 'Community' },
  { to: '/community/blood', label: 'Blood Community' },
  { to: '/community/organ', label: 'Organ Community' },
  { to: '/campaigns', label: 'Campaigns' },
  { to: '/health-lab', label: 'AI Health Lab' },
  { to: '/disease', label: 'Disease' },
  { to: '/marketplace', label: 'Marketplace' },
  { to: '/organ', label: 'Organ Donation' },
  { to: '/chat', label: 'Chat' },
]

const PRIMARY_TOS = new Set(['/', '/blood', '/hospitals', '/emergency', '/community', '/health-lab', '/disease'])
const PRIMARY_NAV = NAV.filter((n) => PRIMARY_TOS.has(n.to))
const MORE_NAV = NAV.filter((n) => !PRIMARY_TOS.has(n.to))

function LogoMark() {
  return (
    <span className="inline-flex items-center justify-center w-8 h-8 rounded-lg bg-brand-600 text-white shrink-0" aria-hidden="true">
      <svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor">
        <path d="M12 2.7C12 2.7 5.5 10.2 5.5 14.6a6.5 6.5 0 0 0 13 0C18.5 10.2 12 2.7 12 2.7Z" />
      </svg>
    </span>
  )
}

function BellIcon() {
  return (
    <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M18 8a6 6 0 0 0-12 0c0 7-3 9-3 9h18s-3-2-3-9" />
      <path d="M13.7 21a2 2 0 0 1-3.4 0" />
    </svg>
  )
}

export default function Layout() {
  const { user, loading, logout } = useAuth()
  const navigate = useNavigate()
  const [notifs, setNotifs] = useState<AppNotification[]>([])
  const [bellOpen, setBellOpen] = useState(false)
  const [moreOpen, setMoreOpen] = useState(false)
  const [toasts, setToasts] = useState<{ id: number; title: string; body?: string }[]>([])
  const [menuOpen, setMenuOpen] = useState(false)
  const wsRef = useRef<WebSocket | null>(null)

  const isAdmin = !!user && (user.role === 'admin' || user.is_admin)
  const isModerator = !!user && user.role === 'moderator'
  // Extra links that live in the "More" dropdown so the desktop bar fits on
  // one row: the remaining public pages plus Admin/Moderation for staff.
  const moreLinks = [
    ...MORE_NAV,
    ...(isAdmin
      ? [
          { to: '/admin', label: 'Admin' },
          { to: '/admin/moderation', label: 'Moderation' },
        ]
      : []),
    ...(isModerator ? [{ to: '/admin/moderation', label: 'Moderation' }] : []),
  ]

  const unread = notifs.filter((n) => !n.is_read).length

  const loadNotifs = async () => {
    if (!user) return
    try {
      setNotifs(await notificationApi.list())
    } catch {
      // notifications are best-effort
    }
  }

  useEffect(() => {
    loadNotifs()
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user?.id])

  useEffect(() => {
    const token = getToken()
    if (!token || !user) return
    const proto = window.location.protocol === 'https:' ? 'wss' : 'ws'
    const ws = new WebSocket(`${proto}://${window.location.host}/ws/notifications?token=${encodeURIComponent(token)}`)
    wsRef.current = ws
    ws.onmessage = (ev) => {
      try {
        const data = JSON.parse(ev.data)
        const toast = { id: Date.now(), title: data.title || 'Notification', body: data.body }
        setToasts((t) => [...t, toast])
        setTimeout(() => setToasts((t) => t.filter((x) => x.id !== toast.id)), 6000)
        loadNotifs()
      } catch {
        // ignore malformed WS frames
      }
    }
    return () => {
      ws.close()
      wsRef.current = null
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user?.id])

  const markRead = async (id: number) => {
    try {
      await notificationApi.markRead(id)
      setNotifs((ns) => ns.map((n) => (n.id === id ? { ...n, is_read: true } : n)))
    } catch {
      // ignore
    }
  }

  return (
    <div className="min-h-screen flex flex-col">
      <header className="bg-white border-b border-gray-200 sticky top-0 z-40">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 h-16 flex items-center gap-4 flex-nowrap">
          <Link to="/" className="shrink-0 flex items-center gap-2 whitespace-nowrap text-lg font-bold tracking-tight text-gray-900 no-underline hover:no-underline">
            <LogoMark />
            LifeLink&nbsp;AI
          </Link>
          <nav className="hidden lg:flex flex-1 min-w-0 items-center gap-5" aria-label="Main">
            {PRIMARY_NAV.map((n) => (
              <NavLink key={n.to} to={n.to} end={n.to === '/'} className={({ isActive }) => `nav-link ${isActive ? 'nav-link-active' : ''}`}>
                {n.label}
              </NavLink>
            ))}
            <div className="relative shrink-0">
              <button
                className="nav-link bg-transparent border-0 cursor-pointer flex items-center gap-1"
                onClick={() => { setMoreOpen(!moreOpen); setBellOpen(false) }}
                aria-expanded={moreOpen}
                aria-haspopup="true"
              >
                More
                <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" aria-hidden="true"><path d="m6 9 6 6 6-6" /></svg>
              </button>
              {moreOpen && (
                <div className="absolute right-0 mt-2 w-52 bg-white border border-gray-200 rounded-xl shadow-xl p-1.5 z-50">
                  {moreLinks.map((n) => (
                    <NavLink
                      key={n.to}
                      to={n.to}
                      className={({ isActive }) => `block px-3 py-2 text-sm rounded-lg no-underline ${isActive ? 'text-brand-600 bg-brand-50 font-medium' : 'text-gray-700 hover:bg-gray-50'}`}
                      onClick={() => setMoreOpen(false)}
                    >
                      {n.label}
                    </NavLink>
                  ))}
                </div>
              )}
            </div>
          </nav>
          <button className="lg:hidden btn btn-secondary btn-sm ml-auto shrink-0" onClick={() => setMenuOpen(!menuOpen)} aria-expanded={menuOpen}>
            Menu
          </button>
          <div className="flex items-center gap-2 shrink-0 ml-auto lg:ml-0">
            {loading ? (
              // Auth still resolving: neutral placeholder so a signed-in user
              // never briefly sees Login/Register on a cold load.
              <div className="skeleton h-8 w-28" aria-hidden="true" />
            ) : user ? (
              <>
                <div className="relative shrink-0">
                  <button className="btn btn-secondary btn-sm relative !px-2.5" onClick={() => { setBellOpen(!bellOpen); setMoreOpen(false) }} aria-label="Notifications">
                    <BellIcon />
                    {unread > 0 && <span className="absolute -top-1.5 -right-1.5 bg-brand-600 text-white text-[11px] leading-4 font-semibold rounded-full px-1.5 min-w-5 text-center">{unread}</span>}
                  </button>
                  {bellOpen && (
                    <div className="absolute right-0 mt-2 w-80 max-w-[calc(100vw-2rem)] bg-white border border-gray-200 rounded-xl shadow-xl p-2 z-50 max-h-96 overflow-auto">
                      <div className="flex justify-between items-center px-2 py-1.5">
                        <span className="font-semibold text-sm text-gray-900">Notifications</span>
                        <Link to="/notifications" className="text-xs" onClick={() => setBellOpen(false)}>View all</Link>
                      </div>
                      {notifs.length === 0 && <p className="text-sm text-gray-500 px-2 py-3">No notifications yet.</p>}
                      {notifs.slice(0, 10).map((n) => (
                        <button
                          key={n.id}
                          className="block w-full text-left px-2 py-2 hover:bg-gray-50 rounded-lg"
                          onClick={() => { markRead(n.id); setBellOpen(false); if (n.link) navigate(n.link) }}
                        >
                          <div className={`text-sm font-semibold ${n.is_read ? 'text-gray-600' : 'text-gray-900'}`}>{n.title}</div>
                          <div className="text-xs text-gray-500">{n.body}</div>
                        </button>
                      ))}
                    </div>
                  )}
                </div>
                <Link to="/profile" className="hidden sm:inline-block max-w-[140px] truncate whitespace-nowrap text-sm font-semibold text-gray-800 no-underline">{user.name}</Link>
                <button className="btn btn-secondary btn-sm shrink-0 whitespace-nowrap" onClick={() => { logout(); navigate('/') }}>Logout</button>
              </>
            ) : (
              <>
                <Link to="/login" className="btn btn-secondary btn-sm">Login</Link>
                <Link to="/register" className="btn btn-primary btn-sm">Register</Link>
              </>
            )}
          </div>
        </div>
        {menuOpen && (
          <nav className="lg:hidden border-t border-gray-100 px-4 py-2 flex flex-col text-sm" aria-label="Mobile">
            {NAV.map((n) => (
              <NavLink
                key={n.to}
                to={n.to}
                end={n.to === '/'}
                className={({ isActive }) => `py-3 border-b border-gray-100 last:border-0 no-underline ${isActive ? 'text-brand-600 font-semibold' : 'text-gray-700'}`}
                onClick={() => setMenuOpen(false)}
              >
                {n.label}
              </NavLink>
            ))}
            <NavLink to="/admin" className="py-3 border-b border-gray-100 no-underline text-gray-700" onClick={() => setMenuOpen(false)}>Admin</NavLink>
            <NavLink to="/admin/moderation" className="py-3 no-underline text-gray-700" onClick={() => setMenuOpen(false)}>Moderation</NavLink>
          </nav>
        )}
      </header>

      <div className="fixed bottom-4 right-4 z-50 flex flex-col gap-2 w-80 max-w-[calc(100vw-2rem)]">
        {toasts.map((t) => (
          <div key={t.id} className="bg-gray-900 text-white rounded-xl px-4 py-3 shadow-xl">
            <div className="font-semibold text-sm">{t.title}</div>
            {t.body && <div className="text-xs text-gray-300">{t.body}</div>}
          </div>
        ))}
      </div>

      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 py-6 sm:py-8">
        <Outlet />
      </main>
      <footer className="bg-white border-t border-gray-200">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-5 flex flex-col sm:flex-row items-start sm:items-center gap-2 sm:gap-6">
          <span className="flex items-center gap-2 shrink-0 text-sm font-bold tracking-tight text-gray-900">
            <LogoMark />
            LifeLink AI
          </span>
          <p className="text-xs leading-5 text-gray-500">
            LifeLink AI — listed hospitals and donors are sample data shown for demonstration. This app does not replace emergency medical care.
          </p>
        </div>
      </footer>
    </div>
  )
}
