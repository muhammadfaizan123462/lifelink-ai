/* LifeLink AI — minimal service worker (PWA basics).
 * Caches the app shell + the offline emergency-numbers page only. API calls
 * are never cached. When a navigation fails (no connection), the offline page
 * is served so the emergency numbers stay reachable. No claim of full
 * offline functionality — only the emergency numbers page works offline.
 */
const CACHE = 'lifelink-shell-v1'
const SHELL = ['/', '/index.html', '/offline.html', '/manifest.webmanifest']

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(CACHE).then((cache) => cache.addAll(SHELL)).then(() => self.skipWaiting()),
  )
})

self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim()),
  )
})

self.addEventListener('fetch', (event) => {
  const { request } = event
  if (request.method !== 'GET') return
  const url = new URL(request.url)

  // API and WebSocket traffic: network only, never cached.
  if (url.pathname.startsWith('/api') || url.pathname.startsWith('/ws')) return

  // Navigations: network first, fall back to the cached shell, then the
  // offline emergency-numbers page.
  if (request.mode === 'navigate') {
    event.respondWith(
      fetch(request)
        .then((response) => {
          const copy = response.clone()
          caches.open(CACHE).then((cache) => cache.put('/index.html', copy))
          return response
        })
        .catch(() =>
          caches.match('/index.html').then((cached) => cached || caches.match('/offline.html')),
        ),
    )
    return
  }

  // Static assets (JS/CSS/icons): cache first, network fills the cache.
  event.respondWith(
    caches.match(request).then(
      (cached) =>
        cached ||
        fetch(request).then((response) => {
          if (response.ok && url.origin === self.location.origin) {
            const copy = response.clone()
            caches.open(CACHE).then((cache) => cache.put(request, copy))
          }
          return response
        }),
    ),
  )
})
