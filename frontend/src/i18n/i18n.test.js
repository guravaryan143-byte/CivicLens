import { readFileSync, readdirSync, statSync } from 'node:fs'
import { fileURLToPath } from 'node:url'
import { join } from 'node:path'
import { describe, expect, it } from 'vitest'
import en from './en.js'
import hi from './hi.js'
import mr from './mr.js'
import { translate } from './index.jsx'

const placeholders = (s) => [...s.matchAll(/\{(\w+)\}/g)].map((m) => m[1]).sort()
const walk = (dir) => readdirSync(dir).flatMap((f) => { const p = join(dir, f); return statSync(p).isDirectory() ? walk(p) : [p] })

describe('translations', () => {
  it('Hindi and Marathi have exactly the same keys as English', () => {
    expect(Object.keys(hi).sort()).toEqual(Object.keys(en).sort())
    expect(Object.keys(mr).sort()).toEqual(Object.keys(en).sort())
  })
  it('every translation keeps the same {placeholders}', () => {
    const bad = []
    for (const k of Object.keys(en)) for (const [name, d] of [['hi', hi], ['mr', mr]]) {
      if (JSON.stringify(placeholders(d[k])) !== JSON.stringify(placeholders(en[k]))) bad.push(`${name}:${k}`)
    }
    expect(bad).toEqual([])
  })
  it('no translation is empty and Hindi/Marathi differ from English for UI text', () => {
    for (const d of [hi, mr]) expect(Object.values(d).every((v) => v.trim().length > 0)).toBe(true)
    expect(hi['nav.report']).not.toBe(en['nav.report'])
    expect(mr['nav.report']).not.toBe(en['nav.report'])
  })
  it('every literal t("key") used in the source exists in the dictionaries', () => {
    const used = new Set()
    const srcDir = fileURLToPath(new URL('..', import.meta.url))
    for (const f of walk(srcDir).filter((p) => /\.(jsx?)$/.test(p) && !p.endsWith('.test.js') && !p.includes(`${join('i18n')}`))) {
      const src = readFileSync(f, 'utf8')
      for (const m of src.matchAll(/\bt\(\s*'([a-z0-9_.]+)'/g)) used.add(m[1])
    }
    expect([...used].filter((k) => !(k in en))).toEqual([])
    expect(used.size).toBeGreaterThan(100)
  })
  it('dynamic key families are fully defined', () => {
    const families = {
      status: ['submitted', 'acknowledged', 'assigned', 'in_progress', 'resolved', 'rejected', 'duplicate'],
      cat: ['pothole', 'garbage_overflow', 'streetlight_outage', 'waterlogging', 'water_leakage', 'sewage_overflow', 'damaged_infrastructure', 'other'],
      level: ['low', 'medium', 'high', 'critical'], severity: ['1', '2', '3', '4', '5'],
      dept: ['roads', 'waste', 'lighting', 'drainage', 'water', 'general'], tag: ['hospital', 'school', 'main_road', 'crowded_area', 'residential'],
      src: ['ai', 'citizen', 'officer', 'default', 'demo_seed'], prov: ['live_ai', 'mock_ai', 'demo_seed', 'template', 'none'],
      hazard: ['traffic_accident_risk', 'pedestrian_injury_risk', 'health_hazard', 'electrical_hazard', 'flooding_risk', 'environmental_damage', 'structural_failure', 'blocked_access'],
      priority: ['severity', 'location', 'community', 'age'],
    }
    const missing = Object.entries(families).flatMap(([f, ks]) => ks.map((k) => `${f}.${k}`)).filter((k) => !(k in en))
    expect(missing).toEqual([])
    for (const k of ['mock_ai', 'demo_seed', 'template']) expect(en[`prov.${k}.hint`]).toBeTruthy()
    for (const k of ['a', 'b', 'c', 'd']) expect(en[`home.ai.${k}`]).toBeTruthy()
    for (const k of ['id', 'issue', 'severity', 'priority', 'status', 'assignee', 'sla']) expect(en[`queue.col.${k}`]).toBeTruthy()
  })
  it('translate() interpolates, falls back to English, then to the key', () => {
    expect(translate('hi', 'home.stats', { open: 3, resolved: 2 })).toContain('3')
    expect(translate('mr', 'nope.key')).toBe('nope.key')
    expect(translate('en', 'sla.due', { d: '2 h' })).toBe('Due in 2 h')
  })
})
