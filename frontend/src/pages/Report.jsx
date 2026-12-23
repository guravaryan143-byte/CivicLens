import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { ArrowLeft, Camera, ImagePlus, LocateFixed, MapPin, Sparkles, X } from 'lucide-react'
import { api } from '../lib/api.js'
import { useI18n } from '../i18n/index.jsx'
import { useMeta } from '../lib/meta.jsx'
import { CATEGORIES, TAGS } from '../lib/constants.js'
import { PinPicker } from '../components/Map.jsx'
import { AssessmentPanel, ComplaintLetter } from '../components/Panels.jsx'
import { CategoryLabel, Plate, ProvenanceBadge, SeverityMark, StatusChip } from '../components/Badges.jsx'
import { Banner, Button, Field, inputCls } from '../components/ui.jsx'

const ACCEPT = ['image/jpeg', 'image/png', 'image/webp']
const NOTE_MAX = 1000

function Step({ n, title, children, done }) {
  return (
    <section className="grid gap-4 sm:grid-cols-[2.5rem_1fr]">
      <p className={`flex size-8 items-center justify-center rounded-full border-2 text-sm font-bold ${done ? 'border-enamel bg-enamel text-on-enamel' : 'border-line text-ink-soft'}`} aria-hidden>{n}</p>
      <div className="min-w-0 space-y-4">
        <h2 className="text-xl font-semibold">{title}</h2>
        {children}
      </div>
    </section>
  )
}

/** Maps the server draft into the shape AssessmentPanel expects (the same shape a saved report has). */
const draftAnalysis = (d) => d.analysis && ({
  provenance: d.ai.provenance, model_name: d.ai.model_name, is_civic_issue: d.analysis.is_civic_issue,
  ai_category: d.analysis.category, category_confidence: d.analysis.category_confidence,
  category_reasoning_en: d.analysis.category_reasoning_en, category_reasoning_local: d.analysis.category_reasoning_local,
  ai_severity: d.analysis.severity, severity_reasoning_en: d.analysis.severity_reasoning_en,
  severity_reasoning_local: d.analysis.severity_reasoning_local, hazards: d.analysis.hazards,
  visual_description_en: d.analysis.visual_description_en, note_summary_en: d.analysis.note_summary_en,
  detected_language: d.analysis.detected_language, category_overridden: false, severity_overridden: false,
})

export default function ReportPage() {
  const { t, lang } = useI18n()
  const { meta } = useMeta()
  const nav = useNavigate()
  const fileInput = useRef(null)
  const cameraInput = useRef(null)

  const [file, setFile] = useState(null)
  const [preview, setPreview] = useState(null)
  const [note, setNote] = useState('')
  const [pos, setPos] = useState(null)
  const [address, setAddress] = useState('')
  const [tags, setTags] = useState([])
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState(null)
  const [gpsMsg, setGpsMsg] = useState('')
  const [draft, setDraft] = useState(null)
  const [category, setCategory] = useState('')
  const [choice, setChoice] = useState('new')
  const [confirmNotCivic, setConfirmNotCivic] = useState(false)
  const [drag, setDrag] = useState(false)

  const maxMb = meta?.limits?.max_upload_mb ?? 8
  useEffect(() => () => preview && URL.revokeObjectURL(preview), [preview])

  const pickFile = useCallback((f) => {
    setError(null)
    if (!f) return
    if (!ACCEPT.includes(f.type)) return setError({ message: t('report.photo.type') })
    if (f.size > maxMb * 1024 * 1024) return setError({ message: t('report.photo.size', { n: maxMb }) })
    setFile(f)
    setPreview(URL.createObjectURL(f))
  }, [maxMb, t])
  const clearFile = () => { setFile(null); setPreview(null); if (fileInput.current) fileInput.current.value = ''; if (cameraInput.current) cameraInput.current.value = '' }

  const useGps = () => {
    setGpsMsg('')
    if (!navigator.geolocation) return setGpsMsg(t('report.loc.nogps'))
    setGpsMsg(t('report.loc.locating'))
    navigator.geolocation.getCurrentPosition(
      (p) => { setPos([p.coords.latitude, p.coords.longitude]); setGpsMsg(t('report.loc.located', { m: Math.round(p.coords.accuracy) })) },
      () => setGpsMsg(t('report.loc.denied')),
      { enableHighAccuracy: true, timeout: 12000 },
    )
  }
  const fillAddress = async () => {
    if (!pos) return
    setGpsMsg(t('report.loc.finding'))
    try {
      const r = await fetch(`https://nominatim.openstreetmap.org/reverse?format=jsonv2&zoom=18&lat=${pos[0]}&lon=${pos[1]}&accept-language=${lang}`)
      const j = await r.json()
      const a = j.address || {}
      const short = [a.road, a.neighbourhood || a.suburb, a.city || a.town || a.village].filter(Boolean).join(', ')
      setAddress((short || j.display_name || '').slice(0, 200))
      setGpsMsg('')
    } catch { setGpsMsg(t('report.loc.address_failed')) }
  }
  const toggleTag = (tag) => setTags((cur) => (cur.includes(tag) ? cur.filter((x) => x !== tag) : [...cur, tag]))

  const ready = (file || note.trim()) && pos
  const analyse = async (runAi = true) => {
    setBusy(true); setError(null)
    const form = new FormData()
    if (file) form.append('image', file)
    form.append('note', note.trim())
    form.append('lat', String(pos[0])); form.append('lng', String(pos[1]))
    form.append('address_text', address.trim())
    form.append('location_tags', tags.join(','))
    form.append('locale', lang)
    form.append('run_ai', String(runAi))
    try {
      const d = await api.createDraft(form)
      setDraft(d)
      setCategory(d.analysis?.category || '')
      setConfirmNotCivic(false)
      setChoice(d.duplicates.find((x) => x.verdict === 'likely_duplicate') ? `support:${d.duplicates[0].public_id}` : 'new')
      window.scrollTo({ top: 0, behavior: 'smooth' })
    } catch (err) { setError(err) } finally { setBusy(false) }
  }

  const notCivic = draft?.analysis && draft.analysis.is_civic_issue === false
  const canSubmit = draft && (draft.analysis || category) && (!notCivic || confirmNotCivic || choice.startsWith('support:'))
  const submit = async () => {
    setBusy(true); setError(null)
    const supporting = choice.startsWith('support:')
    try {
      const res = await api.confirm({
        draft_id: draft.id,
        decision: supporting ? 'support_existing' : 'create',
        existing_public_id: supporting ? choice.slice(8) : undefined,
        category: !supporting && category && category !== draft.analysis?.category ? category : (!draft.analysis ? category : undefined),
        confirm_not_civic: !supporting && notCivic ? confirmNotCivic : undefined,
      })
      nav(`/reports/${res.report.public_id}`, { state: { just: res.result } })
    } catch (err) {
      setError(err)
      if (err.code === 'draft_expired') setDraft(null)
    } finally { setBusy(false) }
  }

  const aiDown = error?.code === 'ai_unavailable'
  const analysis = useMemo(() => draft && draftAnalysis(draft), [draft])

  // ───────────────────────── review stage ─────────────────────────
  if (draft) {
    return (
      <div className="mx-auto max-w-5xl space-y-6 px-4 py-8 sm:px-6">
        <button type="button" onClick={() => { setDraft(null); setError(null) }} className="inline-flex items-center gap-1.5 text-sm font-semibold text-ink-soft hover:text-ink"><ArrowLeft className="size-4" aria-hidden />{t('report.back_edit')}</button>
        <h1 className="text-3xl font-semibold">{t('report.review.title')}</h1>
        {error && <Banner tone="error">{error.message}</Banner>}
        {draft.ai.provenance === 'none' && <Banner tone="warn" title={t('report.noai.title')}>{t('report.noai.body')}</Banner>}
        {draft.duplicate_check === 'unavailable' && <Banner tone="warn">{t('report.dup.unavailable')}</Banner>}

        <div className="grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.2fr)]">
          <div className="space-y-4">
            {preview && <img src={preview} alt={t('report.photo.alt')} className="max-h-80 w-full rounded border border-line object-cover" />}
            <div className="rounded border border-line bg-surface p-3 text-sm">
              <p className="text-xs font-bold text-ink-soft">{t('report.note.label')}</p>
              <p className="mt-1 whitespace-pre-line">{draft.note || '—'}</p>
              {draft.address_text && <p className="mt-2 flex items-center gap-1.5 text-ink-soft"><MapPin className="size-3.5" aria-hidden />{draft.address_text}</p>}
            </div>
            {draft.analysis?.complaint_body_en && <ComplaintLetter letter={{ subject: draft.analysis.complaint_subject_en, body: draft.analysis.complaint_body_en }} />}
          </div>

          <div className="space-y-5">
            {notCivic && (
              <Banner tone="warn" title={t('report.notcivic.title')}>
                <p>{draft.analysis.rejection_reason}</p>
                <label className="mt-2 flex items-start gap-2 font-semibold text-ink">
                  <input type="checkbox" checked={confirmNotCivic} onChange={(e) => setConfirmNotCivic(e.target.checked)} className="mt-1" />
                  {t('report.notcivic.confirm')}
                </label>
              </Banner>
            )}
            <AssessmentPanel analysis={analysis} />
            <Field label={draft.analysis ? t('report.category.confirm') : t('report.category.choose')} htmlFor="category" hint={draft.analysis ? t('report.category.hint') : undefined}>
              <select id="category" className={inputCls} value={category} onChange={(e) => setCategory(e.target.value)}>
                {!draft.analysis && <option value="">{t('report.category.placeholder')}</option>}
                {CATEGORIES.map((c) => <option key={c} value={c}>{t(`cat.${c}`)}</option>)}
              </select>
            </Field>
            {draft.analysis && <p className="text-sm"><span className="font-semibold">{t('assess.severity')}:</span> <SeverityMark severity={draft.analysis.severity} /></p>}
          </div>
        </div>

        {draft.duplicates.length > 0 && (
          <section className="rounded border border-marigold bg-surface p-4" aria-labelledby="dup-h">
            <h2 id="dup-h" className="text-xl font-semibold">{t('report.dup.title')}</h2>
            <p className="mt-1 text-sm text-ink-soft">{t('report.dup.lead', { m: meta?.limits?.duplicate_radius_m ?? 100 })}</p>
            <fieldset className="mt-4 space-y-3" aria-labelledby="dup-h">
              {draft.duplicates.map((d) => (
                <label key={d.public_id} className={`flex cursor-pointer gap-3 rounded border p-3 ${choice === `support:${d.public_id}` ? 'border-enamel bg-enamel-soft' : 'border-line'}`}>
                  <input type="radio" name="dup" className="mt-1" checked={choice === `support:${d.public_id}`} onChange={() => setChoice(`support:${d.public_id}`)} />
                  <span className="min-w-0 flex-1 space-y-1 text-sm">
                    <span className="flex flex-wrap items-center gap-2"><Plate id={d.public_id} /><StatusChip status={d.report.status} /><CategoryLabel category={d.report.category} /></span>
                    <span className="block text-ink-soft">{d.report.summary}</span>
                    <span className="block text-xs text-ink-soft">
                      {t('report.dup.match', { m: Math.round(d.distance_m), s: Math.round(d.similarity * 100) })} · <strong>{t(`dup.${d.verdict}`)}</strong>
                      {' · '}<Link to={`/reports/${d.public_id}`} target="_blank" className="font-semibold text-enamel underline">{t('report.dup.view')}</Link>
                    </span>
                    {d.report.is_demo && <span className="tape-label inline-block rounded px-1.5 text-[0.7rem] font-bold">{t('prov.demo_seed.short')}</span>}
                  </span>
                </label>
              ))}
              <label className={`flex cursor-pointer gap-3 rounded border p-3 ${choice === 'new' ? 'border-enamel bg-enamel-soft' : 'border-line'}`}>
                <input type="radio" name="dup" className="mt-1" checked={choice === 'new'} onChange={() => setChoice('new')} />
                <span className="text-sm font-semibold">{t('report.dup.different')}</span>
              </label>
            </fieldset>
          </section>
        )}

        <div className="flex flex-wrap items-center gap-3 border-t border-line pt-5">
          <Button size="lg" onClick={submit} loading={busy} disabled={!canSubmit}>
            {choice.startsWith('support:') ? t('report.submit.support') : t('report.submit')}
          </Button>
          <p className="text-xs text-ink-soft">{t('report.submit.note')}</p>
        </div>
      </div>
    )
  }

  // ───────────────────────── input stage ─────────────────────────
  return (
    <div className="mx-auto max-w-3xl space-y-10 px-4 py-8 sm:px-6">
      <div>
        <h1 className="text-3xl font-semibold sm:text-4xl">{t('report.title')}</h1>
        <p className="mt-2 text-ink-soft">{t('report.lead')}</p>
      </div>
      {meta?.ai && <div className="flex flex-wrap items-center gap-2 text-sm text-ink-soft"><ProvenanceBadge provenance={meta.ai.mode === 'live' ? 'live_ai' : 'mock_ai'} model={meta.ai.model} /><span>{meta.ai.notice}</span></div>}

      {error && (
        <Banner tone="error" title={aiDown ? t('report.ai_down.title') : undefined}
          action={aiDown && <Button size="sm" variant="secondary" onClick={() => analyse(false)} loading={busy}>{t('report.ai_down.continue')}</Button>}>
          {error.message}{aiDown && <> {t('report.ai_down.body')}</>}
        </Banner>
      )}

      <Step n="1" title={t('report.step.describe')} done={Boolean(file || note.trim())}>
        <div
          onDragOver={(e) => { e.preventDefault(); setDrag(true) }} onDragLeave={() => setDrag(false)}
          onDrop={(e) => { e.preventDefault(); setDrag(false); pickFile(e.dataTransfer.files?.[0]) }}
          className={`rounded border-2 border-dashed p-4 ${drag ? 'border-enamel bg-enamel-soft' : 'border-line'}`}
        >
          {preview ? (
            <div className="relative">
              <img src={preview} alt={t('report.photo.alt')} className="max-h-72 w-full rounded object-cover" />
              <button type="button" onClick={clearFile} className="absolute right-2 top-2 rounded bg-ink/80 p-1.5 text-paper hover:bg-ink" aria-label={t('report.photo.remove')}><X className="size-4" /></button>
            </div>
          ) : (
            <div className="flex flex-col items-center gap-3 py-6 text-center">
              <ImagePlus className="size-8 text-ink-soft" aria-hidden />
              <p className="text-sm text-ink-soft">{t('report.photo.hint', { n: maxMb })}</p>
              <div className="flex flex-wrap justify-center gap-2">
                <Button type="button" variant="secondary" icon={Camera} onClick={() => cameraInput.current?.click()}>{t('report.photo.camera')}</Button>
                <Button type="button" variant="secondary" icon={ImagePlus} onClick={() => fileInput.current?.click()}>{t('report.photo.choose')}</Button>
              </div>
            </div>
          )}
          <input ref={fileInput} type="file" accept={ACCEPT.join(',')} className="sr-only" tabIndex={-1} aria-label={t('report.photo.choose')} onChange={(e) => pickFile(e.target.files?.[0])} />
          <input ref={cameraInput} type="file" accept="image/*" capture="environment" className="sr-only" tabIndex={-1} aria-label={t('report.photo.camera')} onChange={(e) => pickFile(e.target.files?.[0])} />
        </div>
        <Field label={t('report.note.label')} htmlFor="note" hint={`${t('report.note.hint')} · ${note.length}/${NOTE_MAX}`}>
          <textarea id="note" rows={4} maxLength={NOTE_MAX} className={inputCls} value={note} onChange={(e) => setNote(e.target.value)} placeholder={t('report.note.placeholder')} />
        </Field>
      </Step>

      <Step n="2" title={t('report.step.locate')} done={Boolean(pos)}>
        <div className="flex flex-wrap items-center gap-2">
          <Button type="button" variant="secondary" icon={LocateFixed} onClick={useGps}>{t('report.loc.use_gps')}</Button>
          <span className="text-sm text-ink-soft" role="status">{gpsMsg || (pos ? t('report.loc.set', { lat: pos[0].toFixed(5), lng: pos[1].toFixed(5) }) : t('report.loc.tap'))}</span>
        </div>
        <div className="overflow-hidden rounded border border-line"><PinPicker value={pos} onChange={setPos} /></div>
        <div className="grid gap-4 sm:grid-cols-[1fr_auto] sm:items-end">
          <Field label={t('report.loc.address')} htmlFor="address" optional optionalLabel={t('common.optional')} hint={t('report.loc.address_hint')}>
            <input id="address" maxLength={200} className={inputCls} value={address} onChange={(e) => setAddress(e.target.value)} />
          </Field>
          <Button type="button" variant="secondary" onClick={fillAddress} disabled={!pos}>{t('report.loc.fill')}</Button>
        </div>
        <fieldset>
          <legend className="text-sm font-semibold">{t('report.tags.title')}</legend>
          <p className="text-xs text-ink-soft">{t('report.tags.hint')}</p>
          <div className="mt-2 flex flex-wrap gap-2">
            {TAGS.map((tag) => (
              <label key={tag} className={`cursor-pointer rounded-full border px-3 py-1.5 text-sm font-semibold ${tags.includes(tag) ? 'border-enamel bg-enamel text-on-enamel' : 'border-line bg-surface'}`}>
                <input type="checkbox" className="sr-only" checked={tags.includes(tag)} onChange={() => toggleTag(tag)} />{t(`tag.${tag}`)}
              </label>
            ))}
          </div>
        </fieldset>
      </Step>

      <Step n="3" title={t('report.step.analyse')} done={false}>
        <p className="text-sm text-ink-soft">{t('report.analyse.lead')}</p>
        <div className="flex flex-wrap items-center gap-3">
          <Button size="lg" icon={Sparkles} onClick={() => analyse(true)} loading={busy} disabled={!ready}>{busy ? t('report.analysing') : t('report.analyse')}</Button>
          {!ready && <p className="text-sm text-ink-soft">{t('report.need_more')}</p>}
        </div>
        {busy && <p className="text-sm text-ink-soft" role="status">{t('report.analysing.hint')}</p>}
      </Step>
    </div>
  )
}
