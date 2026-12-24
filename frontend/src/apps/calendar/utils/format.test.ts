import { fromAny, fromPartial } from '@total-typescript/shoehorn'
import { beforeAll, describe, expect, it } from 'vitest'

//// Neoffice — the French locale and weekSpanLabel, for « in French » below.
import dayjs from './dayjs'
import { formatAlertPhrase, getRepeatMessage, weekSpanLabel, type RecurrenceRule } from './format'

import 'dayjs/esm/locale/fr'

beforeAll(() => {
  window.__ = (text: string, args?: (string | number)[]) =>
    args ? text.replace(/\{(\d+)\}/g, (_, i) => String(args[Number(i)])) : text
})

describe('getRepeatMessage', () => {
  it('describes an ordinary rule', () => {
    expect(
      getRepeatMessage(
        fromPartial<import('./format').RecurrenceRule>({ frequency: 'weekly', interval: 1 }),
      ),
    ).toBe('Every week')
  })

  it('names the days of a weekly rule in week order', () => {
    const byDay = ['tu', 'we', 'mo', 'th', 'fr'].map((day) => ({ day }))
    expect(
      getRepeatMessage(
        fromPartial<import('./format').RecurrenceRule>({ frequency: 'weekly', interval: 1, byDay }),
      ),
    ).toBe('Every week on Monday, Tuesday, Wednesday, Thursday, Friday')
  })

  it('starts the week on Sunday, as the grid does', () => {
    const byDay = ['sa', 'su'].map((day) => ({ day }))
    expect(
      getRepeatMessage(
        fromPartial<import('./format').RecurrenceRule>({ frequency: 'weekly', interval: 1, byDay }),
      ),
    ).toBe('Every week on Sunday, Saturday')
  })

  it('keeps a day it does not recognise, at the end', () => {
    const byDay = [{ day: 'xx' }, { day: 'mo' }]
    expect(
      getRepeatMessage(
        fromPartial<import('./format').RecurrenceRule>({ frequency: 'weekly', interval: 1, byDay }),
      ),
    ).toContain('Monday')
  })

  it('is unchanged for a rule naming one nth day', () => {
    expect(
      getRepeatMessage(
        fromPartial<import('./format').RecurrenceRule>({
          frequency: 'monthly',
          interval: 1,
          byDay: [{ day: 'tu', nthOfPeriod: 2 }],
        }),
      ),
    ).toBe('Every month on the 2nd Tuesday')
  })

  it('says nothing about a rule it cannot read', () => {
    expect(getRepeatMessage(fromPartial<import('./format').RecurrenceRule>({}))).toBe('')
    expect(
      getRepeatMessage(fromAny<Parameters<typeof getRepeatMessage>[0], unknown>(undefined)),
    ).toBe('')
    expect(getRepeatMessage(fromPartial<import('./format').RecurrenceRule>({ interval: 1 }))).toBe(
      '',
    )
  })
})

describe('formatAlertPhrase', () => {
  const offset = (number: number, unit: string, extra = {}) => ({
    type: 'OffsetTrigger',
    number,
    unit,
    direction: -1,
    relative_to: 'Start',
    ...extra,
  })

  it('reads an offset as a phrase, singular and plural', () => {
    expect(formatAlertPhrase(offset(10, 'minutes'))).toBe('Notification 10 minutes before start')
    expect(formatAlertPhrase(offset(1, 'days'))).toBe('Notification 1 day before start')
    expect(formatAlertPhrase(offset(2, 'days'))).toBe('Notification 2 days before start')
  })

  it('keeps direction and anchor', () => {
    expect(formatAlertPhrase(offset(1, 'hours', { direction: 1 }))).toBe(
      'Notification 1 hour after start',
    )
    expect(formatAlertPhrase(offset(15, 'minutes', { relative_to: 'End' }))).toBe(
      'Notification 15 minutes before end',
    )
  })

  it('names how the reader is told', () => {
    expect(formatAlertPhrase(offset(10, 'minutes', { action: 'Email' }))).toBe(
      'Email 10 minutes before start',
    )
    expect(formatAlertPhrase(offset(10, 'minutes', { action: 'Display' }))).toBe(
      'Notification 10 minutes before start',
    )
  })

  it('names the event start rather than a zero offset', () => {
    expect(formatAlertPhrase(offset(0, 'minutes'))).toBe('Notification at time of event')
  })

  it('spells an absolute trigger the way the row reads it', () => {
    expect(formatAlertPhrase({ type: 'AbsoluteTrigger', date: '2026-09-08', time: '09:00' })).toBe(
      'Notification on 8 Sep at 9:00 am',
    )
  })
})

//// Neoffice — upstream named the days, their rank and the hours in English in every language (24.12.2026):
//// « Chaque semaine le Monday », « Chaque mois le 4th », « le 8 sept. à 2:00 pm ».
describe('in French', () => {
  const french = <T>(say: () => T): T => {
    dayjs.locale('fr')
    try {
      return say()
    } finally {
      dayjs.locale('en')
    }
  }
  const repeat = (rule: Partial<RecurrenceRule>) =>
    french(() => getRepeatMessage(fromPartial<RecurrenceRule>(rule)))

  it('names the days', () => {
    const byDay = [{ day: 'we' }, { day: 'mo' }]
    expect(repeat({ frequency: 'weekly', interval: 1, byDay })).toBe(
      'Every week on lundi, mercredi',
    )
    const last = [{ day: 'th', nthOfPeriod: -1 }]
    expect(repeat({ frequency: 'monthly', interval: 1, byDay: last })).toBe(
      'Every month on the last jeudi',
    )
  })

  //// Neoffice — upstream counts the week from Sunday in every language, « le dimanche, samedi » (25.12.2026).
  it('starts the week on Monday, as the grid does', () => {
    const byDay = [{ day: 'su' }, { day: 'sa' }]
    expect(repeat({ frequency: 'weekly', interval: 1, byDay })).toBe(
      'Every week on samedi, dimanche',
    )
  })

  it('gives a day of the month its French rank', () => {
    const on = (day: number) => repeat({ frequency: 'monthly', interval: 1, byMonthDay: [day] })
    expect(on(1)).toBe('Every month on the 1er')
    expect(on(24)).toBe('Every month on the 24')
  })

  //// Neoffice — the page reads the words of every application of its site: see everyFew in format.ts.
  it('asks the words another application says otherwise as words of their own', () => {
    const asked: unknown[][] = []
    const said = window.__
    window.__ = (...call: Parameters<typeof said>) => {
      asked.push([call[0], call[2]])
      return said(...call)
    }
    try {
      repeat({ frequency: 'monthly', interval: 1, byDay: [{ day: 'th', nthOfPeriod: 4 }] })
      repeat({ frequency: 'weekly', interval: 2 })
      //// Neoffice — a last day and a reminder too: another application says « jusqu'à », another « procès-verbal ».
      repeat({ frequency: 'daily', interval: 2, until: '2026-12-31T00:00:00Z' })
      formatAlertPhrase({ type: 'OffsetTrigger', number: -10, unit: 'minutes', direction: -1 })
    } finally {
      window.__ = said
    }
    expect(asked).toContainEqual(['4th', 'Weekday of the month'])
    expect(asked).toContainEqual(['Every {0} {1}', 'Weeks and years'])
    //// Neoffice — each with its context.
    expect(asked).toContainEqual(['Every {0} {1}', 'Days and months'])
    expect(asked).toContainEqual(['{0} until {1}', 'Repetition'])
    expect(asked).toContainEqual(['minutes', 'Length of time'])
  })

  it('names a week as the reader writes a date', () => {
    expect(weekSpanLabel('2026-12-21', '2026-12-27').label).toBe('Dec 21 – 27')
    expect(french(() => weekSpanLabel('2026-12-21', '2026-12-27').label)).toBe('21 – 27 déc.')
    expect(french(() => weekSpanLabel('2026-12-28', '2027-01-03'))).toEqual({
      label: '28 déc. – 3 janv.',
      year: '2027',
    })
  })

  it('gives the hour of an alert on the 24-hour clock', () => {
    const alert = { type: 'AbsoluteTrigger', date: '2026-09-08', time: '14:00' }
    expect(french(() => formatAlertPhrase(alert))).toBe('Notification on 8 sept. at 14:00')
  })
})
