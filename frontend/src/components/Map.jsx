import { useEffect, useMemo } from 'react'
import L from 'leaflet'
import { Circle, CircleMarker, MapContainer, Marker, Popup, TileLayer, Tooltip, useMap, useMapEvents } from 'react-leaflet'
import { Link } from 'react-router-dom'
import { useI18n } from '../i18n/index.jsx'
import { MAP_CENTER, SEVERITY_HEX } from '../lib/constants.js'
import { CategoryLabel, Plate, SeverityMark, StatusChip } from './Badges.jsx'

const TILES = 'https://tile.openstreetmap.org/{z}/{x}/{y}.png'
const ATTRIBUTION = '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
const CLOSED = ['resolved', 'rejected', 'duplicate']

function FitBounds({ points, max = 15 }) {
  const map = useMap()
  const key = points.length ? `${points.length}:${points[0][0].toFixed(4)}` : '0'
  useEffect(() => {
    if (!points.length) return
    map.fitBounds(L.latLngBounds(points), { padding: [36, 36], maxZoom: max })
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, map])
  return null
}

function FlyTo({ position, zoom = 17 }) {
  const map = useMap()
  useEffect(() => { if (position) map.flyTo(position, Math.max(map.getZoom(), zoom), { duration: 0.6 }) }, [position?.[0], position?.[1]]) // eslint-disable-line
  return null
}

export function SeverityLegend({ className = '' }) {
  const { t } = useI18n()
  return (
    <div className={`flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-ink-soft ${className}`} aria-label={t('map.legend')}>
      <span className="font-semibold text-ink">{t('map.legend')}</span>
      {[1, 2, 3, 4, 5].map((s) => (
        <span key={s} className="inline-flex items-center gap-1.5">
          <span className="inline-block rounded-full border border-white/70 shadow-sm" style={{ width: 8 + s * 2.4, height: 8 + s * 2.4, background: SEVERITY_HEX[s] }} />{s}
        </span>
      ))}
      <span className="inline-flex items-center gap-1.5"><span className="inline-block size-3 rounded-full border-2 border-dashed border-ink-soft" />{t('map.legend.closed')}</span>
    </div>
  )
}

export function ReportMap({ reports, selectedId, onSelect, className = 'h-full', fit = true, interactive = true }) {
  const { t } = useI18n()
  const points = useMemo(() => reports.map((r) => [r.lat, r.lng]), [reports])
  return (
    <MapContainer center={MAP_CENTER} zoom={13} className={`${className} z-0`} scrollWheelZoom={interactive} dragging={interactive} zoomControl={interactive}>
      <TileLayer url={TILES} attribution={ATTRIBUTION} maxZoom={19} />
      {fit && <FitBounds points={points} />}
      {reports.map((r) => {
        const closed = CLOSED.includes(r.status)
        const selected = r.public_id === selectedId
        return (
          <CircleMarker
            key={r.public_id}
            center={[r.lat, r.lng]}
            radius={(selected ? 5 : 0) + 5 + r.severity * 1.7}
            pathOptions={{
              color: selected ? '#14202b' : closed ? '#5f6f7b' : '#ffffff',
              weight: selected ? 3 : closed ? 2 : 1.5,
              dashArray: closed ? '3 3' : undefined,
              fillColor: SEVERITY_HEX[r.severity], fillOpacity: closed ? 0.25 : 0.85,
            }}
            eventHandlers={{ click: () => onSelect?.(r.public_id) }}
          >
            <Popup>
              <div className="space-y-1.5 text-sm" style={{ minWidth: 190 }}>
                <Plate id={r.public_id} />
                <p className="font-semibold"><CategoryLabel category={r.category} /></p>
                <div className="flex flex-wrap items-center gap-2"><StatusChip status={r.status} /><SeverityMark severity={r.severity} withLabel={false} /></div>
                {r.address_text && <p className="text-ink-soft">{r.address_text}</p>}
                <Link className="popup-link" to={`/reports/${r.public_id}`}>{t('map.open_report')}</Link>
              </div>
            </Popup>
          </CircleMarker>
        )
      })}
    </MapContainer>
  )
}

const pinIcon = L.divIcon({
  className: 'civiclens-pin',
  iconSize: [30, 40], iconAnchor: [15, 38],
  html: `<svg width="30" height="40" viewBox="0 0 30 40" xmlns="http://www.w3.org/2000/svg" aria-hidden="true">
    <path d="M15 1C7.3 1 1.5 6.8 1.5 14.2c0 9.6 13.5 24.8 13.5 24.8S28.5 23.8 28.5 14.2C28.5 6.8 22.7 1 15 1z" fill="#1550a0" stroke="#fff" stroke-width="2"/>
    <circle cx="15" cy="14.5" r="5" fill="#f2b400"/></svg>`,
})

function ClickToPlace({ onChange }) {
  useMapEvents({ click: (e) => onChange([e.latlng.lat, e.latlng.lng]) })
  return null
}

export function PinPicker({ value, onChange, className = 'h-72' }) {
  return (
    <MapContainer center={value || MAP_CENTER} zoom={value ? 17 : 13} className={`${className} z-0 rounded`} scrollWheelZoom>
      <TileLayer url={TILES} attribution={ATTRIBUTION} maxZoom={19} />
      <ClickToPlace onChange={onChange} />
      {value && (
        <>
          <Marker position={value} icon={pinIcon} draggable
            eventHandlers={{ dragend: (e) => { const p = e.target.getLatLng(); onChange([p.lat, p.lng]) } }} />
          <FlyTo position={value} />
        </>
      )}
    </MapContainer>
  )
}

export function HotspotMap({ hotspots, onSelect, selectedId, className = 'h-96' }) {
  const { t } = useI18n()
  const points = useMemo(() => hotspots.map((h) => [h.center_lat, h.center_lng]), [hotspots])
  return (
    <MapContainer center={MAP_CENTER} zoom={13} className={`${className} z-0 rounded`} scrollWheelZoom>
      <TileLayer url={TILES} attribution={ATTRIBUTION} maxZoom={19} />
      <FitBounds points={points} max={14} />
      {hotspots.map((h) => (
        <Circle
          key={h.id} center={[h.center_lat, h.center_lng]} radius={160 + h.count * 40}
          pathOptions={{ color: SEVERITY_HEX[Math.min(5, Math.max(1, h.max_severity))], weight: h.id === selectedId ? 4 : 2, fillOpacity: 0.28 }}
          eventHandlers={{ click: () => onSelect?.(h.id) }}
        >
          <Tooltip direction="top" sticky>{h.label} · {t('insights.hotspot.count', { n: h.count })}</Tooltip>
        </Circle>
      ))}
    </MapContainer>
  )
}
