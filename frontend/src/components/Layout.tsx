import { useEffect, useRef, useState } from 'react'
import { Link, Outlet, useNavigate } from 'react-router-dom'
import { useAuth } from '../auth'
import { getToken, notificationApi, AppNotification } from '../api'

const NAV = [
  { to: '/', label: 'Home' },
  { to: '/blood', label: 'Blood' },
  { to: '/hospitals', label: 'Hospitals' },
  { to: '/emergency', label: 'Emergency' },
  { to: '/community', label: 'Community' },
  { to: '/campaigns', label: 'Campaigns' },
  { to: '/health-lab', label: 'AI Health Lab' },
  { to: '/marketplace', label: 'Marketplace' },
  { to: '/organ', label: 'Organ Donation' },
  { to: '/chat', label: 'Chat' },
]

const PRIMARY_TOS = new Set(['/', '/blood', '/hospitals', '/emergency', '/community', '/health-lab'])
const PRIMARY_NAV = NAV.filter((n) => PRIMARY_TOS.has(n.to))
const MORE_NAV = NAV.filter((n) => !PRIMARY_TOS.has(n.to))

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
        <div className="max-w-7xl mx-auto px-3 sm:px-4 py-2 flex items-center gap-3 flex-nowrap">
          <Link to="/" className="shrink-0 whitespace-nowrap text-xl font-bold text-red-700 no-underline hover:no-underline">
            ❤️ LifeLink AI
          </Link>
          <nav className="hidden lg:flex flex-1 min-w-0 items-center gap-4 whitespace-nowrap text-sm">
            {PRIMARY_NAV.map((n) => (
              <Link key={n.to} to={n.to} className="shrink-0 text-gray-700 hover:text-red-700 no-underline">
                {n.label}
              </Link>
            ))}
            <div className="relative shrink-0">
              <button
                className="text-gray-700 hover:text-red-700 bg-transparent border-0 p-0 cursor-pointer text-sm"
                onClick={() => { setMoreOpen(!moreOpen); setBellOpen(false) }}
                aria-expanded={moreOpen}
                aria-haspopup="true"
              >
                More ▾
              </button>
              {moreOpen && (
                <div className="absolute right-0 mt-2 w-48 bg-white border border-gray-200 rounded-lg shadow-lg p-1 z-50">
                  {moreLinks.map((n) => (
                    <Link
                      key={n.to}
                      to={n.to}
                      className="block px-3 py-2 text-sm text-gray-700 hover:text-red-700 hover:bg-gray-50 rounded no-underline"
                      onClick={() => setMoreOpen(false)}
                    >
                      {n.label}
                    </Link>
                  ))}
                </div>
              )}
            </div>
          </nav>
          <button className="lg:hidden btn btn-outline !px-2 !py-1 ml-auto shrink-0" onClick={() => setMenuOpen(!menuOpen)}>
            Menu
          </button>
          <div className="flex items-center gap-2 shrink-0">
            {loading ? (
              // Auth still resolving: neutral placeholder so a signed-in user
              // never briefly sees Login/Register on a cold load.
              <div className="h-8 w-28 rounded-full bg-gray-200 animate-pulse" aria-hidden="true" />
            ) : user ? (
              <>
                <div className="relative shrink-0">
                  <button className="btn btn-outline !px-2 !py-1 relative shrink-0" onClick={() => { setBellOpen(!bellOpen); setMoreOpen(false) }} aria-label="Notifications">
                    🔔 {unread > 0 && <span className="absolute -top-1 -right-1 bg-red-600 text-white text-xs rounded-full px-1.5">{unread}</span>}
                  </button>
                  {bellOpen && (
                    <div className="absolute right-0 mt-2 w-80 bg-white border border-gray-200 rounded-lg shadow-lg p-2 z-50 max-h-96 overflow-auto">
                      <div className="flex justify-between items-center px-2 py-1">
                        <span className="font-semibold text-sm">Notifications</span>
                        <Link to="/notifications" className="text-xs" onClick={() => setBellOpen(false)}>View all</Link>
                      </div>
                      {notifs.length === 0 && <p className="text-sm text-gray-500 px-2 py-3">No notifications yet.</p>}
                      {notifs.slice(0, 10).map((n) => (
                        <button
                          key={n.id}
                          className="block w-full text-left px-2 py-2 hover:bg-gray-50 rounded"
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
                <button className="btn btn-outline !py-1 shrink-0 whitespace-nowrap" onClick={() => { logout(); navigate('/') }}>Logout</button>
              </>
            ) : (
              <>
                <Link to="/login" className="btn btn-outline !py-1">Login</Link>
                <Link to="/register" className="btn btn-primary !py-1">Register</Link>
              </>
            )}
          </div>
        </div>
        {menuOpen && (
          <nav className="lg:hidden px-4 pb-3 flex flex-col gap-2 text-sm">
            {NAV.map((n) => (
              <Link key={n.to} to={n.to} className="text-gray-700" onClick={() => setMenuOpen(false)}>{n.label}</Link>
            ))}
            <Link to="/admin" className="text-gray-700" onClick={() => setMenuOpen(false)}>Admin</Link>
            <Link to="/admin/moderation" className="text-gray-700" onClick={() => setMenuOpen(false)}>Moderation</Link>
          </nav>
        )}
      </header>

      <div className="fixed bottom-4 right-4 z-50 flex flex-col gap-2 w-80">
        {toasts.map((t) => (
          <div key={t.id} className="bg-gray-900 text-white rounded-lg px-4 py-3 shadow-lg">
            <div className="font-semibold text-sm">{t.title}</div>
            {t.body && <div className="text-xs text-gray-300">{t.body}</div>}
          </div>
        ))}
      </div>

      <main className="flex-1 max-w-7xl w-full mx-auto px-4 py-6">
        <Outlet />
      </main>
      <footer className="bg-white border-t border-gray-200 py-4 text-center text-xs text-gray-500">
        LifeLink AI — listed hospitals and donors are sample data shown for demonstration. This app does not replace emergency medical care.
      </footer>
    </div>
  )
}
