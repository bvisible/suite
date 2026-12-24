//// Neoffice — added file (no upstream equivalent): what the page says of a calendar from Google, Outlook or Apple.
import { afterEach, beforeEach, describe, expect, it } from 'vitest'

import { isLate, outsideServices, outsideStanding, timeSince } from './outsideCalendars'

const NOW = Date.parse('2026-12-24T14:00:00Z')
const state = (read_at: string | null, trouble = '') => ({ service: 'Google', read_at, trouble })

beforeEach(() => {
  document.documentElement.lang = 'fr'
  window.__ = (text: string, values?: unknown) =>
    text.replace(/\{(\d+)\}/g, (_, index) => String([values].flat()[Number(index)]))
})
afterEach(() => document.documentElement.removeAttribute('lang'))

//// The space of « 6 min » is a narrow one.
const plain = (text: string) => text.replace(/\s/g, ' ')

describe('a calendar from outside', () => {
  it('says how long ago it was read, in the language of the page', () => {
    expect(
      [
        '2026-12-24T13:59:30Z',
        '2026-12-24T13:54:00Z',
        '2026-12-24T11:01:00Z',
        '2026-12-23T11:00:00Z',
        '2026-12-20T14:00:00Z',
      ].map((at) => plain(timeSince(at, NOW))),
    ).toEqual(['just now', 'il y a 6 min', 'il y a 2 h', 'hier', 'il y a 4 j'])
    expect(timeSince(null, NOW)).toBe('')
  })

  it('says when it was last read, and in trouble that this was the last time', () => {
    expect(plain(outsideStanding(state('2026-12-24T13:54:00Z'), NOW))).toBe(
      'To read, read again il y a 6 min',
    )
    expect(plain(outsideStanding(state('2026-12-24T11:01:00Z', 'Not found.'), NOW))).toBe(
      'Last read il y a 2 h',
    )
    expect(outsideStanding(state(null, 'Not found.'), NOW)).toBe('Not read yet')
    expect(outsideStanding(state(null), NOW)).toBe('To read')
  })

  it('warns in the menu once an hour has gone by without a reading, not at the first miss', () => {
    expect(isLate(state('2026-12-24T13:40:00Z', 'Not found.'), NOW)).toBe(false)
    expect(isLate(state('2026-12-24T12:59:00Z', 'Not found.'), NOW)).toBe(true)
    expect(isLate(state(null, 'Not found.'), NOW)).toBe(true)
    //// Read well, however long ago: the source had nothing new, or the page has been open since.
    expect(isLate(state('2026-12-20T12:59:00Z'), NOW)).toBe(false)
  })

  it('says how to find the address at each service the server knows', () => {
    //// The names are the server's (neoffice_theme/calendar_connectors.py, SERVICES).
    expect(outsideServices().map((each) => each.service)).toEqual([
      'Google',
      'Outlook',
      'iCloud',
      'Other',
    ])
    for (const { title, steps } of outsideServices()) {
      expect(title).toBeTruthy()
      expect(steps.length).toBeGreaterThan(0)
    }
  })
})
