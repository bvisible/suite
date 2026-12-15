//// Neoffice — added file (no upstream equivalent): the pages send `erp_dates` (the dates of the ERP) with the calendar
//// list, the events of a window and the density of the mini month, and the answers then hold rows that are not JMAP
//// objects. The contract has to take both, or the client refuses to send the request ("input.erp_dates is not
//// allowed") or the answer ("include_in_availability is required") and the Calendar loads nothing.
import { describe, expect, it } from 'vitest'

import { api } from './api'

const window = {
  account: 'a1',
  from_date: '2026-12-01T00:00:00Z',
  to_date: '2026-12-31T00:00:00Z',
  time_zone: 'Europe/Zurich',
}

const erpCalendar = {
  name: 'a1|erp:events',
  account: 'a1',
  id: 'erp:events',
  _name: 'Events',
  color: null,
  default: 0,
  visible: 1,
  may_write_all: 0,
  may_delete: 0,
  virtual: 1,
  read_only: 1,
  palette: 'blue',
  icon: 'lucide-calendar-days',
  scoped: 0,
  scope: 'mine',
}

const erpEvent = {
  name: 'a1|erp:tasks:todo:x1',
  account: 'a1',
  id: 'erp:tasks:todo:x1',
  uid: 'erp:tasks:todo:x1',
  recurrence_id: null,
  organizer: '',
  calendars: [
    { calendar: 'a1|erp:tasks', calendar_id: 'erp:tasks', calendar_name: 'Tasks', color: null },
  ],
  status: 'Confirmed',
  draft: 0,
  title: 'A task',
  start: '2026-12-04T00:00:00',
  duration: 'P1D',
  time_zone: 'Europe/Zurich',
  recurrence_id_time_zone: '',
  recurrence_rule: '{}',
  show_without_time: 1,
  privacy: '',
  free_busy_status: '',
  description: '',
  locations: [],
  links: [],
  participants: [],
  alerts: [],
  use_default_alerts: 0,
  created_utc: '2026-12-15T11:44:23Z',
  updated_utc: '2026-12-15T11:44:23Z',
  origin: false,
  may_invite_self: 0,
  may_invite_others: 0,
  hide_attendees: 0,
  creation: '2026-12-15T11:44:23Z',
  modified: '2026-12-15T11:44:23Z',
  sequence: 0,
  virtual: 1,
  read_only: 1,
  source: 'tasks',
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

  it('takes a calendar of the ERP, which has no availability setting', async () => {
    const validators = await api.calendars.list.loadValidators?.()
    expect(() => validators?.validateOutput([erpCalendar])).not.toThrow()
  })

  it('takes an event of the ERP, which has a creation and no created', async () => {
    const validators = await api.events.sharedWindow.loadValidators?.()
    expect(() => validators?.validateOutput([erpEvent])).not.toThrow()
  })
})
