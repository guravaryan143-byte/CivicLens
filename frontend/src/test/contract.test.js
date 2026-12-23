// Runs the REAL frontend API client against a RUNNING backend. Skipped unless CIVICLENS_CONTRACT=1.
//   backend:  AI_MODE=mock python -m app.cli seed && uvicorn app.main:app_factory --factory
//   frontend: npm run test:contract
import { describe, expect, it } from 'vitest'
import { api, setToken } from '../lib/api.js'

const enabled = process.env.CIVICLENS_CONTRACT === '1'
const jpeg = () => {
  // smallest valid JPEG (1x1) so the backend's real image pipeline accepts it
  const b64 = '/9j/4AAQSkZJRgABAQEASABIAAD/2wBDAAMCAgICAgMCAgIDAwMDBAYEBAQEBAgGBgUGCQgKCgkICQkKDA8MCgsOCwkJDRENDg8QEBEQCgwSExIQEw8QEBD/yQALCAABAAEBAREA/8wABgAQEAX/2gAIAQEAAD8A0s8g/9k='
  return new Blob([Uint8Array.from(atob(b64), (c) => c.charCodeAt(0))], { type: 'image/jpeg' })
}

describe.skipIf(!enabled)('frontend client ↔ live backend contract', () => {
  const email = `contract.${Date.now()}@example.com`
  let publicId

  it('meta and public data have the fields the UI reads', async () => {
    const meta = await api.meta()
    expect(meta.ai).toMatchObject({ mode: expect.stringMatching(/live|mock/), model: expect.any(String), notice: expect.any(String) })
    expect(meta.categories).toHaveLength(8)
    expect(meta.limits.max_upload_mb).toBeGreaterThan(0)
    const stats = await api.publicStats()
    expect(stats).toMatchObject({ open: expect.any(Number), demo_records: expect.any(Number), all_demo: expect.any(Boolean) })
    const list = await api.publicReports({ limit: 5 })
    expect(list.items[0]).toMatchObject({ public_id: expect.stringMatching(/^CL-\d{4}-\d{5}$/), ai: { provenance: expect.any(String) } })
  })

  it('citizen journey: register → draft (multipart) → confirm → mine → detail', async () => {
    const reg = await api.register({ email, full_name: 'Contract Test', password: 'Contract#123', preferred_language: 'hi' })
    setToken(reg.access_token)
    expect((await api.me()).preferred_language).toBe('hi')

    const form = new FormData()
    form.append('image', jpeg(), 'p.jpg')
    form.append('note', 'सड़क पर गहरा गड्ढा, बहुत खतरनाक')
    form.append('lat', '19.2'); form.append('lng', '72.95'); form.append('address_text', 'Contract Lane')
    form.append('location_tags', 'school,main_road'); form.append('locale', 'hi'); form.append('run_ai', 'true')
    const draft = await api.createDraft(form)
    expect(draft.analysis).toMatchObject({ category: 'pothole', is_civic_issue: true })
    expect(draft.ai.provenance).toMatch(/mock_ai|live_ai/)
    expect(Array.isArray(draft.duplicates)).toBe(true)

    const res = await api.confirm({ draft_id: draft.id, decision: 'create' })
    expect(res.result).toBe('created')
    publicId = res.report.public_id
    expect(res.report.priority.components).toHaveLength(4)

    const mine = await api.mine()
    expect(mine.items.map((r) => r.public_id)).toContain(publicId)
    const detail = await api.report(publicId)
    expect(detail.analysis.provenance).toMatch(/mock_ai|live_ai/)
    expect(detail.timeline[0].type).toBe('created')
  })

  it('officer journey: login → queue → act → analytics → brief', async () => {
    const login = await api.login('officer.roads@civiclens.demo', process.env.DEMO_PASSWORD || 'CivicLens#Demo1')
    setToken(login.access_token)
    const q = await api.officer.queue({ q: publicId, status: 'open' })
    expect(q.items.map((r) => r.public_id)).toContain(publicId)
    const officers = await api.officer.officers()
    expect(officers.items.length).toBeGreaterThan(0)
    let r = await api.officer.action(publicId, 'status', { status: 'acknowledged' })
    expect(r.status).toBe('acknowledged')
    r = await api.officer.action(publicId, 'assign', { officer_id: officers.items[0].id })
    expect(r.status).toBe('assigned')
    r = await api.officer.action(publicId, 'priority', { override_level: 'critical', note: 'contract test' })
    expect(r.priority_level).toBe('critical')
    await expect(api.officer.action(publicId, 'status', { status: 'resolved' })).rejects.toMatchObject({ code: 'note_required', status: 422 })
    const a = await api.officer.analytics(30)
    expect(a.hotspots.length).toBeGreaterThan(0)
    const b = await api.officer.brief({ days: 30, language: 'en' })
    expect(['template', 'live_ai']).toContain(b.provenance)
  })

  it('role separation holds through the client', async () => {
    setToken(null)
    await expect(api.officer.queue({})).rejects.toMatchObject({ status: 401 })
    const reg = await api.register({ email: `c2.${Date.now()}@example.com`, full_name: 'Other Citizen', password: 'Contract#123', preferred_language: 'en' })
    setToken(reg.access_token)
    await expect(api.officer.queue({})).rejects.toMatchObject({ status: 403, code: 'forbidden' })
  })
})
