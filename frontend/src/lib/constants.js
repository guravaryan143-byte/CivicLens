export const SEVERITY_VAR = { 1: 'var(--sev-1)', 2: 'var(--sev-2)', 3: 'var(--sev-3)', 4: 'var(--sev-4)', 5: 'var(--sev-5)' }
// Resolved hex values for Leaflet/Recharts (they cannot read CSS variables inside SVG attributes reliably).
export const SEVERITY_HEX = { 1: '#7f98a6', 2: '#d9a400', 3: '#ee8420', 4: '#d23f1c', 5: '#86183a' }
export const STATUS_FLOW = ['submitted', 'acknowledged', 'assigned', 'in_progress', 'resolved']
export const OPEN = ['submitted', 'acknowledged', 'assigned', 'in_progress']
export const CATEGORIES = ['pothole', 'garbage_overflow', 'streetlight_outage', 'waterlogging', 'water_leakage', 'sewage_overflow', 'damaged_infrastructure', 'other']
export const TAGS = ['hospital', 'school', 'main_road', 'crowded_area', 'residential']
export const LEVELS = ['low', 'medium', 'high', 'critical']
export const DEPARTMENTS = ['roads', 'waste', 'lighting', 'drainage', 'water', 'general']
// Default map centre: the backend's demo centre (overridable at build time).
export const MAP_CENTER = [
  Number(import.meta.env.VITE_MAP_CENTER_LAT ?? 19.076),
  Number(import.meta.env.VITE_MAP_CENTER_LNG ?? 72.8777),
]
