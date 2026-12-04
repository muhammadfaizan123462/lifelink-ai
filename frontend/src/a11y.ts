// LifeLink AI — accessibility settings (Phase 3).
// Font size + low-bandwidth mode, persisted in localStorage and applied to
// <html> as data attributes, so they take effect before React renders and
// survive a reload. Font size is a plain rem scale on the root element;
// low-bandwidth disables animations/transitions and swaps the Leaflet map
// for a plain list (see MapView). Both are user preferences, not medical
// settings, and they never leave the device.
export type FontSize = 'normal' | 'large' | 'xlarge'

export interface A11ySettings {
  fontSize: FontSize
  lowBandwidth: boolean
}

const KEY = 'lifelink_a11y'

const DEFAULTS: A11ySettings = { fontSize: 'normal', lowBandwidth: false }

export function getA11ySettings(): A11ySettings {
  try {
    const raw = localStorage.getItem(KEY)
    if (!raw) return DEFAULTS
    const parsed = JSON.parse(raw) as Partial<A11ySettings>
    return {
      fontSize: parsed.fontSize === 'large' || parsed.fontSize === 'xlarge' ? parsed.fontSize : 'normal',
      lowBandwidth: parsed.lowBandwidth === true,
    }
  } catch {
    return DEFAULTS
  }
}

export function saveA11ySettings(settings: A11ySettings): void {
  try {
    localStorage.setItem(KEY, JSON.stringify(settings))
  } catch {
    // Storage unavailable (private mode) — settings apply for this session.
  }
  applyA11ySettings(settings)
}

export function applyA11ySettings(settings: A11ySettings): void {
  const html = document.documentElement
  html.dataset.fontsize = settings.fontSize
  html.dataset.lowband = settings.lowBandwidth ? '1' : '0'
}
