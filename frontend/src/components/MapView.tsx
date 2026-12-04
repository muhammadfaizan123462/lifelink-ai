import { useEffect, useRef, useState } from 'react'
import L from 'leaflet'
import { getA11ySettings } from '../a11y'

export interface MapMarker {
  lat: number
  lng: number
  label: string
  /** 'donor' (crimson "+" pin) by default; 'place' (slate pin) for the searched city/location; 'hospital' (white "H" on a crimson circle). */
  kind?: 'donor' | 'place' | 'hospital'
}

function markerIcon(kind: 'donor' | 'place' | 'hospital') {
  if (kind === 'hospital') {
    // White "H" on a deep-crimson circle — deliberately NOT a "+" sign, which
    // is already used for donors and reads as an "add" button.
    return L.divIcon({
      className: '',
      html: `<div style="background:#991b1b;color:#fff;border-radius:9999px;width:26px;height:26px;display:flex;align-items:center;justify-content:center;font-weight:700;border:2px solid #fff;box-shadow:0 1px 4px rgba(0,0,0,.4);font-size:13px;">H</div>`,
      iconSize: [26, 26],
      iconAnchor: [13, 13],
    })
  }
  if (kind === 'place') {
    return L.divIcon({
      className: '',
      html: `<div style="background:#334155;color:#fff;border-radius:9999px;width:26px;height:26px;display:flex;align-items:center;justify-content:center;border:2px solid #fff;box-shadow:0 1px 4px rgba(0,0,0,.4);"><span style="width:8px;height:8px;border-radius:9999px;background:#fff;display:block;"></span></div>`,
      iconSize: [26, 26],
      iconAnchor: [13, 13],
    })
  }
  return L.divIcon({
    className: '',
    html: `<div style="background:#dc2626;color:#fff;border-radius:9999px;width:26px;height:26px;display:flex;align-items:center;justify-content:center;font-weight:700;border:2px solid #fff;box-shadow:0 1px 4px rgba(0,0,0,.4);font-size:13px;">+</div>`,
    iconSize: [26, 26],
    iconAnchor: [13, 13],
  })
}

export default function MapView({ markers, center, zoom = 12, height = 360 }: { markers: MapMarker[]; center: [number, number]; zoom?: number; height?: number }) {
  // Low-bandwidth mode (Profile → Accessibility): no map tiles, no Leaflet
  // — just the same places as a plain list, with coordinates. Read once
  // per render; the setting is applied on load and on save.
  const lowBand = getA11ySettings().lowBandwidth
  const ref = useRef<HTMLDivElement>(null)
  const mapRef = useRef<L.Map | null>(null)
  const [tilesLoaded, setTilesLoaded] = useState(false)

  useEffect(() => {
    if (lowBand) return
    if (!ref.current || mapRef.current) return
    const map = L.map(ref.current).setView(center, zoom)
    const tiles = L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
      maxZoom: 19,
    })
    // Hide the "Loading map…" placeholder once tiles arrive. If the tiles
    // fail outright, hide it too — the markers are still drawn on the map
    // and a stuck "Loading…" veil would be worse than a bare map.
    tiles.on('load', () => setTilesLoaded(true))
    tiles.on('tileerror', () => setTilesLoaded(true))
    tiles.addTo(map)
    mapRef.current = map
    // The map can be mounted inside a container that is hidden on small
    // screens (e.g. the hospital finder's desktop column); re-check its size
    // whenever the viewport changes so it never stays stuck at 0px.
    const onResize = () => map.invalidateSize()
    window.addEventListener('resize', onResize)
    return () => {
      window.removeEventListener('resize', onResize)
      map.remove()
      mapRef.current = null
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  useEffect(() => {
    const map = mapRef.current
    if (!map) return
    map.eachLayer((layer: L.Layer) => {
      if (layer instanceof L.Marker || layer instanceof L.CircleMarker) map.removeLayer(layer)
    })
    markers.forEach((m) => {
      L.marker([m.lat, m.lng], { icon: markerIcon(m.kind ?? 'donor') }).addTo(map).bindPopup(m.label)
    })
    if (markers.length > 0) {
      // Frame every pin (donors + searched place) instead of jumping to the
      // first donor, so spread-out results stay visible together.
      const bounds = L.latLngBounds(markers.map((m) => L.latLng(m.lat, m.lng)))
      map.fitBounds(bounds, { padding: [32, 32], maxZoom: zoom })
    } else {
      map.setView(center, zoom)
    }
  }, [markers, center, zoom])

  return (
    <div className="relative w-full overflow-hidden rounded-xl bg-gray-100" style={{ height, zIndex: 0 }}>
      {lowBand ? (
        // Plain list instead of the map — same places, no tiles to load.
        <ul className="absolute inset-0 overflow-auto bg-white p-3 space-y-2 text-sm">
          {markers.length === 0 && <li className="text-gray-500">No places to show.</li>}
          {markers.map((m, i) => (
            <li key={i} className="border-b border-gray-100 pb-2 last:border-0">
              <span className="font-semibold text-gray-900">{m.label}</span>{' '}
              <span className="text-gray-500 font-latin">
                {m.lat.toFixed(4)}, {m.lng.toFixed(4)}
              </span>
            </li>
          ))}
        </ul>
      ) : (
        <>
          <div ref={ref} style={{ height: '100%', width: '100%', zIndex: 0 }} />
          {!tilesLoaded && (
            <div className="absolute inset-0 flex flex-col items-center justify-center gap-1 bg-gray-100 text-gray-500">
              <span className="text-sm font-semibold">Loading map…</span>
              <span className="text-xs">Map tiles are still arriving — markers appear once the map is ready.</span>
            </div>
          )}
        </>
      )}
    </div>
  )
}
