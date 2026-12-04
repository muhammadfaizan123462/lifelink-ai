import { useEffect, useRef, useState } from 'react'
import { Link, NavLink, Outlet, useNavigate } from 'react-router-dom'
import { useAuth } from '../auth'
import { getToken, notificationApi, AppNotification } from '../api'
import { useLang } from '../i18n'
import Onboarding from './Onboarding'

// Desktop primary nav (brief: Home, Blood, Hospitals, Emergency, Community,
// Health, More, language, notifications, profile). "Health" is one slot that
// opens a dropdown with AI Health Lab + Disease Prediction, so the two
// overlapping health pages read as one section.
const PRIMARY = [
  { to: '/', key: 'nav.home' },
  { to: '/blood', key: 'nav.blood' },
  { to: '/organ', key: 'nav.organ' },
  { to: '/hospitals', key: 'nav.hospitals' },
  { to: '/emergency', key: 'nav.emergency', emergency: true },
  { to: '/community', key: 'nav.community' },
]
const HEALTH_NAV = [
  { to: '/health-lab', key: 'nav.healthLab' },
  { to: '/disease', key: 'nav.disease' },
  // Phase 3 — AI navigation assistant (finds things, never diagnoses).
  { to: '/assistant', key: 'nav.assistant' },
]
// Phase 2 — Services dropdown: the hub plus the main ecosystem pages.
// (Maternal + Elderly live on the hub; the full list is there too.)
const SERVICES_NAV = [
  { to: '/services', key: 'phase2.services.title' },
  { to: '/doctors', key: 'phase2.services.doctors' },
  { to: '/appointments', key: 'phase2.services.appointments' },
  { to: '/pharmacy', key: 'phase2.services.pharmacy' },
  { to: '/labs', key: 'phase2.services.labs' },
  { to: '/ambulance', key: 'phase2.services.ambulance' },
  { to: '/first-aid', key: 'phase2.services.firstAid' },
  { to: '/my-health', key: 'phase2.services.myHealth' },
  { to: '/family', key: 'phase2.services.family' },
  { to: '/learn', key: 'phase2.services.learn' },
  { to: '/help', key: 'phase2.services.help' },
  { to: '/drives', key: 'phase2.services.drives' },
  { to: '/maternal', key: 'phase2.services.maternal' },
  { to: '/elderly', key: 'phase2.services.elderly' },
  // Phase 3 — timeline, mental-health support, privacy centre.
  { to: '/timeline', key: 'phase3.services.timeline' },
  { to: '/mental-health', key: 'phase3.services.mentalHealth' },
  { to: '/privacy', key: 'phase3.services.privacy' },
]
// Everything else lives in the "More" dropdown. (Organ Donation is a top-level
// nav item now, not here — blood and organ donation each have their own place.)
const MORE_NAV = [
  { to: '/community/blood', key: 'nav.bloodCommunity' },
  { to: '/community/organ', key: 'nav.organCommunity' },
  { to: '/campaigns', key: 'nav.campaigns' },
  { to: '/marketplace', key: 'nav.marketplace' },
  { to: '/chat', key: 'nav.chat' },
]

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

function HomeIcon() {
  return (
    <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="m3 10 9-7 9 7v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z" />
      <path d="M9 22V12h6v10" />
    </svg>
  )
}

function DropIcon() {
  return (
    <svg width="22" height="22" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
      <path d="M12 2.7C12 2.7 5.5 10.2 5.5 14.6a6.5 6.5 0 0 0 13 0C18.5 10.2 12 2.7 12 2.7Z" />
    </svg>
  )
}

function AlertIcon() {
  return (
    <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0Z" />
      <path d="M12 9v4" />
      <path d="M12 17h.01" />
    </svg>
  )
}

function HospitalIcon() {
  return (
    <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M3 21h18" />
      <path d="M5 21V7l7-4 7 4v14" />
      <path d="M12 9v6" />
      <path d="M9 12h6" />
    </svg>
  )
}

function DotsIcon() {
  return (
    <svg width="22" height="22" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
      <circle cx="5" cy="12" r="1.8" />
      <circle cx="12" cy="12" r="1.8" />
      <circle cx="19" cy="12" r="1.8" />
    </svg>
  )
}

function ChevronDown() {
  return (
    <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" aria-hidden="true"><path d="m6 9 6 6 6-6" /></svg>
  )
}

export default function Layout() {
  const { user, loading, logout } = useAuth()
  const { lang, setLang, t } = useLang()
  const navigate = useNavigate()
  const [notifs, setNotifs] = useState<AppNotification[]>([])
  const [bellOpen, setBellOpen] = useState(false)
  const [moreOpen, setMoreOpen] = useState(false)
  const [healthOpen, setHealthOpen] = useState(false)
  const [servicesOpen, setServicesOpen] = useState(false)
  const [sheetOpen, setSheetOpen] = useState(false)
  const [toasts, setToasts] = useState<{ id: number; title: string; body?: string }[]>([])
  const wsRef = useRef<WebSocket | null>(null)

  const isAdmin = !!user && (user.role === 'admin' || user.is_admin)
  const isModerator = !!user && user.role === 'moderator'
  const moreLinks = [
    ...MORE_NAV,
    ...(isAdmin
      ? [
          { to: '/admin', key: 'nav.admin' },
          { to: '/admin/moderation', key: 'nav.moderation' },
        ]
      : []),
    ...(isModerator ? [{ to: '/admin/moderation', key: 'nav.moderation' }] : []),
  ]
  // Mobile "More" sheet: everything not on the bottom tab bar. Organ is a
  // top-level desktop nav item, so it is listed here explicitly (like
  // Community) — otherwise it would vanish from the sheet on phones.
  const sheetLinks = [
    { to: '/community', key: 'nav.community' },
    { to: '/organ', key: 'nav.organ' },
    ...HEALTH_NAV,
    ...SERVICES_NAV,
    ...moreLinks,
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
        setToasts((prev) => [...prev, toast])
        setTimeout(() => setToasts((prev) => prev.filter((x) => x.id !== toast.id)), 6000)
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

  const closeDropdowns = () => {
    setBellOpen(false)
    setMoreOpen(false)
    setHealthOpen(false)
  }

  // Phase 3 — four languages (Urdu, English, Pashto, Roman Urdu). A
  // native <select> keeps it compact and fully keyboard/screen-reader
  // accessible; four buttons would not fit the header.
  const langSwitch = (
    <select
      className="rounded-lg border border-gray-300 bg-white px-2 py-1.5 text-xs font-semibold text-gray-700 shrink-0 max-w-[7.5rem]"
      value={lang}
      onChange={(e) => setLang(e.target.value as typeof lang)}
      aria-label={t('common.language')}
    >
      <option value="ur">اردو</option>
      <option value="en">English</option>
      <option value="ps">پښتو</option>
      <option value="ur-roman">Roman Urdu</option>
    </select>
  )

  return (
    <div className="min-h-screen flex flex-col pb-16 lg:pb-0">
      {/* Skip link (Phase 3 accessibility): first Tab stop, jumps to content. */}
      <a href="#main" className="skip-link">{t('common.skipToContent')}</a>
      <header className="bg-white border-b border-gray-200 sticky top-0 z-40">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 h-16 flex items-center gap-3 sm:gap-4 flex-nowrap">
          <Link to="/" className="shrink-0 flex items-center gap-2 whitespace-nowrap text-lg font-bold tracking-tight text-gray-900 no-underline hover:no-underline">
            <LogoMark />
            <span className="font-latin">LifeLink&nbsp;AI</span>
          </Link>
          <nav className="hidden lg:flex flex-1 min-w-0 items-center gap-5" aria-label="Main">
            {PRIMARY.map((n) => (
              <NavLink
                key={n.to}
                to={n.to}
                end={n.to === '/'}
                className={({ isActive }) =>
                  `nav-link ${isActive ? 'nav-link-active' : ''} ${n.emergency ? '!text-brand-600 font-bold' : ''}`
                }
              >
                {t(n.key)}
              </NavLink>
            ))}
            <div className="relative shrink-0">
              <button
                className="nav-link bg-transparent border-0 cursor-pointer flex items-center gap-1"
                onClick={() => { setServicesOpen(!servicesOpen); setMoreOpen(false); setHealthOpen(false); setBellOpen(false) }}
                aria-expanded={servicesOpen}
                aria-haspopup="true"
              >
                {t('nav.services')}
                <ChevronDown />
              </button>
              {servicesOpen && (
                <div className="absolute right-0 mt-2 w-52 max-h-96 overflow-auto bg-white border border-gray-200 rounded-xl shadow-xl p-1.5 z-50">
                  {SERVICES_NAV.map((n) => (
                    <NavLink
                      key={n.to}
                      to={n.to}
                      className={({ isActive }) => `block px-3 py-2 text-sm rounded-lg no-underline ${isActive ? 'text-brand-600 bg-brand-50 font-medium' : 'text-gray-700 hover:bg-gray-50'}`}
                      onClick={() => setServicesOpen(false)}
                    >
                      {t(n.key)}
                    </NavLink>
                  ))}
                </div>
              )}
            </div>
            <div className="relative shrink-0">
              <button
                className="nav-link bg-transparent border-0 cursor-pointer flex items-center gap-1"
                onClick={() => { setHealthOpen(!healthOpen); setMoreOpen(false); setBellOpen(false); setServicesOpen(false) }}
                aria-expanded={healthOpen}
                aria-haspopup="true"
              >
                {t('nav.health')}
                <ChevronDown />
              </button>
              {healthOpen && (
                <div className="absolute right-0 mt-2 w-52 bg-white border border-gray-200 rounded-xl shadow-xl p-1.5 z-50">
                  {HEALTH_NAV.map((n) => (
                    <NavLink
                      key={n.to}
                      to={n.to}
                      className={({ isActive }) => `block px-3 py-2 text-sm rounded-lg no-underline ${isActive ? 'text-brand-600 bg-brand-50 font-medium' : 'text-gray-700 hover:bg-gray-50'}`}
                      onClick={() => setHealthOpen(false)}
                    >
                      {t(n.key)}
                    </NavLink>
                  ))}
                </div>
              )}
            </div>
            <div className="relative shrink-0">
              <button
                className="nav-link bg-transparent border-0 cursor-pointer flex items-center gap-1"
                onClick={() => { setMoreOpen(!moreOpen); setHealthOpen(false); setBellOpen(false); setServicesOpen(false) }}
                aria-expanded={moreOpen}
                aria-haspopup="true"
              >
                {t('nav.more')}
                <ChevronDown />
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
                      {t(n.key)}
                    </NavLink>
                  ))}
                </div>
              )}
            </div>
          </nav>
          <div className="flex items-center gap-2 shrink-0 ml-auto lg:ml-0">
            {langSwitch}
            {loading ? (
              // Auth still resolving: neutral placeholder so a signed-in user
              // never briefly sees Login/Register on a cold load.
              <div className="skeleton h-8 w-28" aria-hidden="true" />
            ) : user ? (
              <>
                <div className="relative shrink-0">
                  <button className="btn btn-secondary btn-sm relative !px-2.5" onClick={() => { setBellOpen(!bellOpen); setMoreOpen(false); setHealthOpen(false); setServicesOpen(false) }} aria-label={t('nav.notifications')}>
                    <BellIcon />
                    {unread > 0 && <span className="absolute -top-1.5 -right-1.5 bg-brand-600 text-white text-[11px] leading-4 font-semibold rounded-full px-1.5 min-w-5 text-center">{unread}</span>}
                  </button>
                  {bellOpen && (
                    <div className="absolute right-0 mt-2 w-80 max-w-[calc(100vw-2rem)] bg-white border border-gray-200 rounded-xl shadow-xl p-2 z-50 max-h-96 overflow-auto">
                      <div className="flex justify-between items-center px-2 py-1.5">
                        <span className="font-semibold text-sm text-gray-900">{t('nav.notifications')}</span>
                        <Link to="/notifications" className="text-xs" onClick={() => setBellOpen(false)}>{t('nav.viewAll')}</Link>
                      </div>
                      {notifs.length === 0 && <p className="text-sm text-gray-500 px-2 py-3">{t('nav.noNotifications')}</p>}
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
                <button className="btn btn-secondary btn-sm shrink-0 whitespace-nowrap" onClick={() => { logout(); navigate('/') }}>{t('nav.logout')}</button>
              </>
            ) : (
              <>
                <Link to="/login" className="btn btn-secondary btn-sm">{t('nav.login')}</Link>
                <Link to="/register" className="btn btn-primary btn-sm">{t('nav.register')}</Link>
              </>
            )}
          </div>
        </div>
      </header>

      {/* Visible demo-data indicator — not a tiny grey footer line. */}
      <div className="demo-ribbon" role="note">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-1.5 flex items-center gap-2">
          <span className="inline-flex items-center text-xs font-bold px-2 py-0.5 rounded-full bg-amber-100 text-amber-900 border border-amber-300 shrink-0">
            {t('common.demoData')}
          </span>
          <span>{t('common.demoDataNote')}</span>
        </div>
      </div>

      <div className="fixed bottom-4 right-4 z-50 flex flex-col gap-2 w-80 max-w-[calc(100vw-2rem)]">
        {toasts.map((toast) => (
          <div key={toast.id} className="bg-gray-900 text-white rounded-xl px-4 py-3 shadow-xl">
            <div className="font-semibold text-sm">{toast.title}</div>
            {toast.body && <div className="text-xs text-gray-300">{toast.body}</div>}
          </div>
        ))}
      </div>

      <main id="main" className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 py-6 sm:py-8">
        <Outlet />
      </main>

      {/* First-visit onboarding walkthrough (3 steps, skippable, once). */}
      <Onboarding />

      <footer className="bg-white border-t border-gray-200">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 py-5 flex flex-col gap-2">
          <div className="flex flex-col sm:flex-row items-start sm:items-center gap-2 sm:gap-6">
            <span className="flex items-center gap-2 shrink-0 text-sm font-bold tracking-tight text-gray-900">
              <LogoMark />
              <span className="font-latin">LifeLink AI</span>
            </span>
            <p className="text-xs leading-5 text-gray-500">{t('common.footerDisclaimer')}</p>
          </div>
          <p className="text-xs leading-5 text-gray-500">
            {t('common.notEmergency')}{' '}
            <a href="tel:1122">{t('common.callRescue')}</a>
            {' · '}
            <a href="tel:115">{t('common.callEdhi')}</a>
            {' · '}
            <a href="tel:15">{t('common.callPolice')}</a>
          </p>
        </div>
      </footer>

      {/* Mobile bottom tab bar: Home, Blood, Emergency, Hospitals, More. */}
      <nav className="bottom-tab-bar lg:hidden" aria-label="Mobile">
        <NavLink to="/" end className={({ isActive }) => `bottom-tab ${isActive ? 'bottom-tab-active' : ''}`}>
          <HomeIcon />
          {t('nav.home')}
        </NavLink>
        <NavLink to="/blood" className={({ isActive }) => `bottom-tab ${isActive ? 'bottom-tab-active' : ''}`}>
          <DropIcon />
          {t('nav.blood')}
        </NavLink>
        <NavLink to="/emergency" className={({ isActive }) => `bottom-tab bottom-tab-emergency ${isActive ? 'bottom-tab-active' : ''}`}>
          <span className="bottom-tab-icon"><AlertIcon /></span>
          {t('nav.emergency')}
        </NavLink>
        <NavLink to="/hospitals" className={({ isActive }) => `bottom-tab ${isActive ? 'bottom-tab-active' : ''}`}>
          <HospitalIcon />
          {t('nav.hospitals')}
        </NavLink>
        <button type="button" className="bottom-tab" onClick={() => { setSheetOpen(!sheetOpen); closeDropdowns() }} aria-expanded={sheetOpen}>
          <DotsIcon />
          {t('nav.more')}
        </button>
      </nav>

      {/* Mobile "More" sheet — everything not on the bottom tab bar. */}
      {sheetOpen && (
        <div className="lg:hidden fixed inset-0 z-50" role="dialog" aria-label={t('nav.more')}>
          <div className="absolute inset-0 bg-gray-900/40" onClick={() => setSheetOpen(false)} aria-hidden="true" />
          <div className="absolute bottom-0 left-0 right-0 bg-white rounded-t-2xl shadow-xl max-h-[75vh] overflow-auto pb-20">
            <div className="px-4 pt-4 pb-2 flex items-center justify-between">
              <span className="font-semibold text-gray-900">{t('nav.more')}</span>
              <button type="button" className="btn btn-ghost btn-sm" onClick={() => setSheetOpen(false)}>
                {t('common.close')}
              </button>
            </div>
            {sheetLinks.map((n) => (
              <NavLink
                key={n.to}
                to={n.to}
                className={({ isActive }) => `block px-4 py-3 border-t border-gray-100 no-underline text-base ${isActive ? 'text-brand-600 font-semibold' : 'text-gray-800'}`}
                onClick={() => setSheetOpen(false)}
              >
                {t(n.key)}
              </NavLink>
            ))}
          </div>
        </div>
      )}
    </div>
  )
}
