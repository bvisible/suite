// //// Neoffice — added file (no upstream equivalent): tests of labels.ts, the dates of a booking in the page's language.
import { afterEach, describe, expect, it } from 'vitest'

import { dayFirstFormat, rangeLabel, timeLabel } from './labels'

const AT = new Date('2026-12-30T14:30:00Z')
const LONG = { weekday: 'long', day: 'numeric', month: 'long', timeZone: 'UTC' } as const
const CLOCK = { hour: 'numeric', minute: '2-digit', timeZone: 'UTC' } as const

describe('the dates of a booking', () => {
  afterEach(() => {
    document.documentElement.lang = ''
  })

  it('are written in the words and on the clock of the page', () => {
    document.documentElement.lang = 'fr'
    expect(dayFirstFormat(LONG).format(AT)).toBe('mercredi 30 décembre')
    expect(dayFirstFormat(CLOCK).format(AT)).toBe('14:30')
    document.documentElement.lang = 'de'
    expect(dayFirstFormat(LONG).format(AT)).toBe('Mittwoch, 30. Dezember')
  })

  it('keep upstream’s English, day first and on twelve hours', () => {
    for (const lang of ['', 'en', 'en-US']) {
      document.documentElement.lang = lang
      expect(dayFirstFormat(LONG).format(AT), lang).toBe('Wednesday 30 December')
      expect(dayFirstFormat(CLOCK).format(AT), lang).toBe('2:30 pm')
    }
  })
})
