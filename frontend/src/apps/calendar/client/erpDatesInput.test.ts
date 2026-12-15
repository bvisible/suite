//// Neoffice — added file (no upstream equivalent): the pages send `erp_dates` (the dates of the ERP) with the calendar
//// list, the events of a window and the density of the mini month; the contract has to list it, or the client refuses to
//// send the request and the Calendar loads nothing ("input.erp_dates is not allowed").
import { describe, expect, it } from 'vitest'

import { api } from './api'

const window = {
  account: 'a1',
  from_date: '2026-12-01T00:00:00Z',
  to_date: '2026-12-31T00:00:00Z',
  time_zone: 'Europe/Zurich',
}

describe('the calendar routes that carry the dates of the ERP', () => {
  it('accepts erp_dates on the calendar list', async () => {
    const validators = await api.calendars.list.loadValidators?.()
    expect(() => validators?.validateInput({ account: 'a1', erp_dates: 1 })).not.toThrow()
    expect(() => validators?.validateInput({ account: 'a1' })).not.toThrow()
    expect(() => validators?.validateInput({ account: 'a1', other: 1 })).toThrow(/not allowed/)
  })

  it.each(['sharedWindow', 'density'] as const)('accepts erp_dates on events.%s', async (name) => {
    const validators = await api.events[name].loadValidators?.()
    expect(() => validators?.validateInput({ ...window, erp_dates: 1 })).not.toThrow()
    expect(() => validators?.validateInput(window)).not.toThrow()
    expect(() => validators?.validateInput({ ...window, other: 1 })).toThrow(/not allowed/)
  })
})
