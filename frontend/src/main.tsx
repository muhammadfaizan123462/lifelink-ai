import React from 'react'
import ReactDOM from 'react-dom/client'
import { BrowserRouter } from 'react-router-dom'
import App from './App'
import { AuthProvider } from './auth'
import { LanguageProvider } from './i18n'
import { applyA11ySettings, getA11ySettings } from './a11y'
import './index.css'
import 'leaflet/dist/leaflet.css'

// Accessibility preferences (font size, low-bandwidth) apply before the
// first paint, so the page never flashes the default size.
applyA11ySettings(getA11ySettings())

// PWA basics: register the service worker in production only, so dev
// reloads never serve a stale cached shell. The worker caches the app
// shell + the offline emergency-numbers page only; API calls are never cached.
if (import.meta.env.PROD && 'serviceWorker' in navigator) {
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('/sw.js').catch(() => {
      // Offline support is best-effort; the app works without it.
    })
  })
}

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <BrowserRouter>
      <LanguageProvider>
        <AuthProvider>
          <App />
        </AuthProvider>
      </LanguageProvider>
    </BrowserRouter>
  </React.StrictMode>,
)
