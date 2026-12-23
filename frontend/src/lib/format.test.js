import { describe, expect, it } from 'vitest'
import { formatDuration, relativeTime, slaState } from './format.js'
import { translate } from '../i18n/index.jsx'

const t = (k, v) => translate('en', k, v)

describe('format helpers', () => {
  const now = Date.parse('2026-12-20T12:00:00Z')
  it('computes SLA state', () => {
    expect(slaState('2026-12-20T14:00:00Z', 'submitted', now)).toEqual({ breached: false, hours: 2 })
    expect(slaState('2026-12-20T10:00:00Z', 'in_progress', now)).toEqual({ breached: true, hours: 2 })
    expect(slaState('2026-12-20T10:00:00Z', 'resolved', now)).toEqual({ closed: true })
    expect(slaState(null, 'submitted', now)).toBeNull()
  })
  it('formats durations', () => {
    expect(formatDuration(0.4, t)).toBe('under an hour')
    expect(formatDuration(5.2, t)).toBe('5 h')
    expect(formatDuration(100, t)).toBe('4 days')
  })
  it('formats relative time in each locale without throwing', () => {
    for (const l of ['en-IN', 'hi-IN', 'mr-IN']) expect(relativeTime('2026-12-19T12:00:00Z', l, now)).toBeTruthy()
  })
})
