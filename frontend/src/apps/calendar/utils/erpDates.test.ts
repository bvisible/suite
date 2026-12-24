//// Neoffice — added file (no upstream equivalent): tests of erpDates.ts (maintenance#1428).
import { describe, expect, it } from 'vitest'

import {
  erpEventRoute,
  isErpCalendar,
  isErpEvent,
  listedDates,
} from '@/apps/calendar/utils/erpDates'

describe('telling the dates of the ERP apart', () => {
  it('reads the flag the server sets, and nothing else', () => {
    expect(isErpCalendar({ virtual: 1 })).toBe(true)
    expect(isErpCalendar({ virtual: 0 })).toBe(false)
    expect(isErpCalendar({ id: 'erp:tasks' })).toBe(false) // an id that merely looks like one is not enough
    expect(isErpCalendar(undefined)).toBe(false)
    expect(isErpEvent({ virtual: 1, read_only: 1 })).toBe(true)
    expect(isErpEvent({})).toBe(false)
    expect(isErpEvent(null)).toBe(false)
  })
})

describe('the lists of dates in the menu', () => {
  it('leave out the one without a single date, and never one of the person', () => {
    const rows = [
      { id: 'mine' },
      { id: 'erp:tasks', virtual: 1, empty: 0, visible: 0 },
      { id: 'erp:quotations', virtual: 1, empty: 1, visible: 1 },
      { id: 'erp:older-server', virtual: 1 },
    ]
    expect(listedDates(rows).map((row) => row.id)).toEqual(['erp:tasks', 'erp:older-server'])
    expect(listedDates(undefined)).toEqual([])
  })
})

describe('where a date opens its document', () => {
  it('follows a page of the desk', () => {
    expect(erpEventRoute({ route: '/app/todo/TODO-1' })).toBe('/app/todo/TODO-1')
    expect(erpEventRoute({ route: '/app/booking-session/BKS-2026-0001' })).toBe(
      '/app/booking-session/BKS-2026-0001',
    )
    expect(erpEventRoute({ route: '/app/dispatch/garage?day=2026-10-12' })).toBe(
      '/app/dispatch/garage?day=2026-10-12',
    )
  })

  it('follows nothing else', () => {
    for (const route of [
      '',
      undefined,
      'https://evil.example/app/todo/x',
      '//evil.example/app/todo/x',
      'javascript:alert(1)',
      '/calendar',
      '/app/todo/a b',
      'app/todo/x',
    ])
      expect(erpEventRoute({ route }), String(route)).toBe('')
    expect(erpEventRoute(null)).toBe('')
  })
})
