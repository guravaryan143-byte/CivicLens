import { useEffect, useState } from 'react'
import { ChevronDown } from 'lucide-react'
import { api } from '../../lib/api.js'
import { useI18n } from '../../i18n/index.jsx'
import { CATEGORIES, LEVELS } from '../../lib/constants.js'
import { Banner, Button, Field, inputCls } from '../../components/ui.jsx'

const TRANSITIONS = {
  submitted: ['acknowledged', 'assigned', 'rejected'], acknowledged: ['assigned', 'in_progress', 'rejected'],
  assigned: ['acknowledged', 'in_progress', 'resolved', 'rejected'], in_progress: ['assigned', 'resolved'],
  resolved: ['in_progress'], rejected: ['submitted'], duplicate: [],
}

function Section({ title, hint, children, defaultOpen = false }) {
  const [open, setOpen] = useState(defaultOpen)
  return (
    <div className="border-b border-line last:border-0">
      <button type="button" onClick={() => setOpen(!open)} aria-expanded={open} className="flex w-full items-center justify-between gap-2 px-4 py-3 text-left">
        <span><span className="block font-semibold">{title}</span>{hint && !open && <span className="block text-xs text-ink-soft">{hint}</span>}</span>
        <ChevronDown className={`size-4 shrink-0 transition-transform ${open ? 'rotate-180' : ''}`} aria-hidden />
      </button>
      {open && <div className="space-y-3 px-4 pb-4">{children}</div>}
    </div>
  )
}

export default function OfficerActions({ report, onUpdated }) {
  const { t } = useI18n()
  const id = report.public_id
  const [officers, setOfficers] = useState([])
  const [busy, setBusy] = useState(null)
  const [error, setError] = useState(null)
  const [done, setDone] = useState(null)
  const [f, setF] = useState({ status: '', statusNote: '', assignee: '', assignNote: '', category: '', catNote: '', severity: '', sevNote: '', level: '', levelNote: '', note: '', visibility: 'internal', mergeInto: '', mergeNote: '' })
  const set = (k) => (e) => setF((x) => ({ ...x, [k]: e.target.value }))
  useEffect(() => { api.officer.officers().then((r) => setOfficers(r.items)).catch(() => {}) }, [])
  useEffect(() => { setF((x) => ({ ...x, assignee: report.assigned_to?.id ? String(report.assigned_to.id) : '' })) }, [report.assigned_to?.id])

  const run = (key, action, body, reset = {}) => async (e) => {
    e.preventDefault()
    setBusy(key); setError(null); setDone(null)
    try {
      const updated = await api.officer.action(id, action, body)
      onUpdated(updated)
      setF((x) => ({ ...x, ...reset }))
      setDone(t('officer.saved'))
    } catch (err) { setError(err) } finally { setBusy(null) }
  }
  const noteField = (k, label, required) => (
    <Field label={label} htmlFor={`${k}-${id}`} optional={!required} optionalLabel={t('common.optional')}>
      <textarea id={`${k}-${id}`} rows={2} maxLength={500} required={required} className={inputCls} value={f[k]} onChange={set(k)} />
    </Field>
  )
  const nextStatuses = TRANSITIONS[report.status] || []
  const closed = ['resolved', 'rejected', 'duplicate'].includes(report.status)

  return (
    <section className="rounded border border-line bg-surface" aria-labelledby="act-h">
      <h2 id="act-h" className="border-b border-line px-4 py-3 text-lg font-semibold">{t('officer.actions')}</h2>
      {(error || done) && <div className="px-4 pt-3">{error ? <Banner tone="error">{error.message}</Banner> : <Banner tone="info">{done}</Banner>}</div>}

      <Section title={t('officer.status')} hint={t('officer.status.hint')} defaultOpen>
        {nextStatuses.length === 0 ? <p className="text-sm text-ink-soft">{t('officer.status.none')}</p> : (
          <form onSubmit={run('status', 'status', { status: f.status, note: f.statusNote || undefined }, { status: '', statusNote: '' })} className="space-y-3">
            <Field label={t('officer.status.new')} htmlFor="st">
              <select id="st" required className={inputCls} value={f.status} onChange={set('status')}>
                <option value="">{t('common.choose')}</option>
                {nextStatuses.map((s) => <option key={s} value={s}>{t(`status.${s}`)}</option>)}
              </select>
            </Field>
            {noteField('statusNote', ['resolved', 'rejected'].includes(f.status) ? t('officer.note.required') : t('officer.note.public'), ['resolved', 'rejected'].includes(f.status))}
            <p className="text-xs text-ink-soft">{t('officer.status.visible')}</p>
            <Button type="submit" size="sm" loading={busy === 'status'} disabled={!f.status}>{t('common.save')}</Button>
          </form>
        )}
      </Section>

      {!closed && (
        <Section title={t('officer.assign')} hint={report.assigned_to ? report.assigned_to.name : t('common.unassigned')}>
          <form onSubmit={run('assign', 'assign', { officer_id: f.assignee ? Number(f.assignee) : null, note: f.assignNote || undefined }, { assignNote: '' })} className="space-y-3">
            <Field label={t('officer.assign.to')} htmlFor="as">
              <select id="as" className={inputCls} value={f.assignee} onChange={set('assignee')}>
                <option value="">{t('common.unassigned')}</option>
                {officers.map((o) => <option key={o.id} value={o.id}>{o.name}{o.department ? ` · ${t(`dept.${o.department}`)}` : ''}</option>)}
              </select>
            </Field>
            {noteField('assignNote', t('officer.note.optional'))}
            <Button type="submit" size="sm" loading={busy === 'assign'}>{t('common.save')}</Button>
          </form>
        </Section>
      )}

      <Section title={t('officer.category')} hint={t(`cat.${report.category}`)}>
        <form onSubmit={run('cat', 'category', { category: f.category, note: f.catNote || undefined }, { category: '', catNote: '' })} className="space-y-3">
          <Field label={t('officer.category.new')} htmlFor="ct">
            <select id="ct" required className={inputCls} value={f.category} onChange={set('category')}>
              <option value="">{t('common.choose')}</option>
              {CATEGORIES.filter((c) => c !== report.category).map((c) => <option key={c} value={c}>{t(`cat.${c}`)}</option>)}
            </select>
          </Field>
          <p className="text-xs text-ink-soft">{t('officer.category.hint')}</p>
          {noteField('catNote', t('officer.note.optional'))}
          <Button type="submit" size="sm" loading={busy === 'cat'} disabled={!f.category}>{t('common.save')}</Button>
        </form>
      </Section>

      <Section title={t('officer.severity')} hint={`${report.severity}/5`}>
        <form onSubmit={run('sev', 'severity', { severity: Number(f.severity), note: f.sevNote }, { severity: '', sevNote: '' })} className="space-y-3">
          <Field label={t('officer.severity.new')} htmlFor="sv">
            <select id="sv" required className={inputCls} value={f.severity} onChange={set('severity')}>
              <option value="">{t('common.choose')}</option>
              {[1, 2, 3, 4, 5].filter((s) => s !== report.severity).map((s) => <option key={s} value={s}>{s} — {t(`severity.${s}`)}</option>)}
            </select>
          </Field>
          {noteField('sevNote', t('officer.note.required'), true)}
          <Button type="submit" size="sm" loading={busy === 'sev'} disabled={!f.severity || f.sevNote.trim().length < 3}>{t('common.save')}</Button>
        </form>
      </Section>

      <Section title={t('officer.priority')} hint={report.priority_override ? t(`level.${report.priority_override}`) : t('officer.priority.none')}>
        <form onSubmit={run('lvl', 'priority', { override_level: f.level || null, note: f.levelNote || undefined }, { levelNote: '' })} className="space-y-3">
          <Field label={t('officer.priority.level')} htmlFor="lv">
            <select id="lv" className={inputCls} value={f.level} onChange={set('level')}>
              <option value="">{t('officer.priority.clear')}</option>
              {LEVELS.map((l) => <option key={l} value={l}>{t(`level.${l}`)}</option>)}
            </select>
          </Field>
          {noteField('levelNote', f.level ? t('officer.note.required') : t('officer.note.optional'), Boolean(f.level))}
          <p className="text-xs text-ink-soft">{t('officer.priority.hint')}</p>
          <Button type="submit" size="sm" loading={busy === 'lvl'}>{t('common.save')}</Button>
        </form>
      </Section>

      <Section title={t('officer.note')}>
        <form onSubmit={run('note', 'notes', { note: f.note, visibility: f.visibility }, { note: '' })} className="space-y-3">
          {noteField('note', t('officer.note.text'), true)}
          <Field label={t('officer.note.visibility')} htmlFor="vis">
            <select id="vis" className={inputCls} value={f.visibility} onChange={set('visibility')}>
              <option value="internal">{t('officer.note.internal')}</option><option value="public">{t('officer.note.publicopt')}</option>
            </select>
          </Field>
          <Button type="submit" size="sm" loading={busy === 'note'} disabled={!f.note.trim()}>{t('common.save')}</Button>
        </form>
      </Section>

      {!closed && (
        <Section title={t('officer.merge')} hint={t('officer.merge.hint')}>
          <form onSubmit={run('merge', 'merge', { into_public_id: f.mergeInto.trim().toUpperCase(), note: f.mergeNote || undefined }, { mergeInto: '', mergeNote: '' })} className="space-y-3">
            <Field label={t('officer.merge.into')} htmlFor="mg" hint={t('officer.merge.help')}>
              <input id="mg" required placeholder="CL-2026-00001" className={inputCls} value={f.mergeInto} onChange={set('mergeInto')} />
            </Field>
            {noteField('mergeNote', t('officer.note.optional'))}
            <Button type="submit" size="sm" variant="danger" loading={busy === 'merge'} disabled={!f.mergeInto.trim()}>{t('officer.merge.do')}</Button>
          </form>
        </Section>
      )}
    </section>
  )
}
