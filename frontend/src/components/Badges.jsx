import { Sparkles, CircleHelp, Construction, Trash2, Lightbulb, CloudRain, Droplets, Waves, Wrench, Calculator } from 'lucide-react'
import { useI18n } from '../i18n/index.jsx'
import { SEVERITY_VAR } from '../lib/constants.js'

export const CATEGORY_ICON = {
  pothole: Construction, garbage_overflow: Trash2, streetlight_outage: Lightbulb, waterlogging: CloudRain,
  water_leakage: Droplets, sewage_overflow: Waves, damaged_infrastructure: Wrench, other: CircleHelp,
}

/** Enamel street-plate for report IDs. */
export const Plate = ({ id }) => <span className="plate">{id}</span>

/** Says exactly where an assessment came from. Anything that is not live AI wears hazard tape. */
export function ProvenanceBadge({ provenance, model, compact = false }) {
  const { t } = useI18n()
  const base = 'inline-flex items-center gap-1.5 rounded px-2 py-0.5 text-xs font-bold'
  if (provenance === 'live_ai') {
    return (
      <span className={`${base} bg-ai-soft text-ai`} title={model}>
        <Sparkles className="size-3.5" aria-hidden />
        {t('prov.live_ai')}{!compact && model ? <span className="font-medium opacity-80">· {model}</span> : null}
      </span>
    )
  }
  if (provenance === 'mock_ai' || provenance === 'demo_seed' || provenance === 'template') {
    return (
      <span className={`${base} tape-label`} title={t(`prov.${provenance}.hint`)}>
        <span className="tape inline-block h-3 w-3 rounded-sm" aria-hidden />
        {t(`prov.${provenance}`)}
      </span>
    )
  }
  return <span className={`${base} border border-line text-ink-soft`}>{t('prov.none')}</span>
}

export function RuleBadge() {
  const { t } = useI18n()
  return (
    <span className="inline-flex items-center gap-1.5 rounded bg-rule-soft px-2 py-0.5 text-xs font-bold text-rule">
      <Calculator className="size-3.5" aria-hidden />{t('prov.rule')}
    </span>
  )
}

const STATUS_TONE = {
  submitted: 'bg-surface-2 text-ink', acknowledged: 'bg-enamel-soft text-enamel', assigned: 'bg-enamel-soft text-enamel',
  in_progress: 'bg-marigold/25 text-ink', resolved: 'bg-ok-soft text-ok', rejected: 'bg-danger-soft text-danger',
  duplicate: 'bg-surface-2 text-ink-soft',
}
export function StatusChip({ status }) {
  const { t } = useI18n()
  return <span className={`inline-block whitespace-nowrap rounded-full px-2.5 py-0.5 text-xs font-bold ${STATUS_TONE[status] || STATUS_TONE.submitted}`}>{t(`status.${status}`)}</span>
}

/** Severity is encoded by number + pips + colour, never colour alone. */
export function SeverityMark({ severity, withLabel = true }) {
  const { t } = useI18n()
  return (
    <span className="inline-flex items-center gap-2" title={`${t('severity.title')} ${severity}/5`}>
      <span className="flex gap-0.5" aria-hidden>
        {[1, 2, 3, 4, 5].map((i) => (
          <span key={i} className="h-3.5 w-1.5 rounded-sm" style={{ background: i <= severity ? SEVERITY_VAR[severity] : 'var(--line)' }} />
        ))}
      </span>
      <span className="text-sm font-semibold">{severity}/5{withLabel ? ` ${t(`severity.${severity}`)}` : ''}</span>
    </span>
  )
}

const LEVEL_TONE = {
  low: 'border-line text-ink-soft', medium: 'border-enamel text-enamel',
  high: 'border-sev-3 bg-sev-3/15 text-ink', critical: 'border-danger bg-danger text-white',
}
export function PriorityTag({ level, score }) {
  const { t } = useI18n()
  return (
    <span className={`inline-flex items-center gap-1.5 whitespace-nowrap rounded border px-2 py-0.5 text-xs font-bold ${LEVEL_TONE[level]}`} style={level === 'high' ? { borderColor: 'var(--sev-3)' } : undefined}>
      {t(`level.${level}`)}{score !== undefined && <span className="font-medium opacity-80">{Math.round(score)}</span>}
    </span>
  )
}

export function CategoryLabel({ category, className = '' }) {
  const { t } = useI18n()
  const Icon = CATEGORY_ICON[category] || CircleHelp
  return <span className={`inline-flex items-center gap-1.5 ${className}`}><Icon className="size-4 shrink-0 text-ink-soft" aria-hidden />{t(`cat.${category}`)}</span>
}

export function DemoTag() {
  const { t } = useI18n()
  return <span className="tape-label rounded px-1.5 py-0.5 text-[0.7rem] font-bold">{t('prov.demo_seed.short')}</span>
}
