import { useEffect, useRef } from 'react'
import L from 'leaflet'

export interface MapMarker {
  lat: number
  lng: number
  label: string
}

export default function MapView({ markers, center, zoom = 12, height = 360 }: { markers: MapMarker[]; center: [number, number]; zoom?: number; height?: number }) {
  const ref = useRef<HTMLDivElement>(null)
  const mapRef = useRef<L.Map | null>(null)

  useEffect(() => {
    if (!ref.current || mapRef.current) return
    const map = L.map(ref.current).setView(center, zoom)
    L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
      maxZoom: 19,
    }).addTo(map)
    mapRef.current = map
    return () => {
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
      const icon = L.divIcon({
        className: '',
        html: `<div style="background:#dc2626;color:#fff;border-radius:9999px;width:26px;height:26px;display:flex;align-items:center;justify-content:center;font-weight:700;border:2px solid #fff;box-shadow:0 1px 4px rgba(0,0,0,.4);font-size:13px;">+</div>`,
        iconSize: [26, 26],
        iconAnchor: [13, 13],
      })
      L.marker([m.lat, m.lng], { icon }).addTo(map).bindPopup(m.label)
    })
    if (markers.length > 0) {
      map.setView([markers[0].lat, markers[0].lng], zoom)
    } else {
      map.setView(center, zoom)
    }
  }, [markers, center, zoom])

  return <div ref={ref} style={{ height, width: '100%', borderRadius: '0.75rem', zIndex: 0 }} />
}
