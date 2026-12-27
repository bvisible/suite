//// Neoffice — beforeEach: what is said of a hidden calendar.
import { beforeEach, describe, expect, it, vi } from 'vitest'

import type { CalendarRow } from '@/apps/calendar/utils/calendars'

import { useCalendarActions } from './useCalendarActions'

//// Neoffice — a list of calendars and what is sent, for the one shown again (upstream: nothing in either).
const state = vi.hoisted(() => ({
  rows: new Array<{ name: string; visible: 0 | 1 }>(),
  sent: vi.fn(async (..._call: unknown[]) => undefined),
}))
vi.mock('@/api', () => ({
  api: { calendar: { calendars: { update: 'update' } } },
  client: { mutation: state.sent },
}))
vi.mock('@/apps/calendar/stores/user', () => ({
  userStore: () => ({ calendars: { data: state.rows } }),
}))

const cal = (extra: Partial<CalendarRow> = {}): CalendarRow => ({
  name: 'acc|a',
  account: 'acc',
  id: 'a',
  _name: 'Team',
  default: 0,
  visible: 1,
  may_write_all: 1,
  may_delete: 1,
  ...extra,
})

const offered = (calendar: CalendarRow) =>
  useCalendarActions()
    .menuOptions(calendar)
    .filter((option) => !option.condition || option.condition())
    .map((option) => option.label)

describe('useCalendarActions', () => {
  it('offers a read-only calendar nothing, so the sidebar draws no options button', () => {
    const readOnly = cal({ may_write_all: 0, may_delete: 0 })

    expect(offered(readOnly)).toEqual([])
    expect(useCalendarActions().hasMenuOptions(readOnly)).toBe(false)
  })

  it('offers a calendar of your own its edits', () => {
    expect(offered(cal())).toEqual(['Edit', 'Set as default', 'Delete'])
  })

  //// Neoffice — a colleague's calendar one may modify is written in; its name, colour and people are its owner's.
  it('offers a colleague’s calendar nothing, whatever one may write in it', () => {
    expect(offered(cal({ owner_name: 'Marie', may_delete: 0 }))).toEqual([])
  })

  //// Neoffice — one from Google, Outlook or Apple: a name and a colour here, nothing written there.
  it('offers a calendar the person follows outside its name, a reading and its removal', () => {
    const followed = cal({
      account: 'external',
      may_write_all: 0,
      outside: { service: 'Google', read_at: null, trouble: '' },
    })
    expect(offered(followed)).toEqual(['Edit', 'Read again now', 'Remove'])
    expect(useCalendarActions().canShare(followed)).toBe(false)
    //// One an integration holds for everybody (the holidays of the company) is not the person's to change.
    expect(offered({ ...followed, outside: undefined, may_delete: 0 })).toEqual([])
  })
})

//// Neoffice — an event saved in a hidden calendar was « created » and appeared nowhere.
describe('a calendar something was written in', () => {
  beforeEach(() => state.sent.mockClear())

  it('is shown again when it was hidden, and stays as it is otherwise', async () => {
    const hidden = cal({ name: 'acc|b', id: 'b', visible: 0 })
    const shown = cal()
    state.rows = [shown, hidden]
    const { showWritten } = useCalendarActions()

    await showWritten('acc|a')
    await showWritten('acc|gone')
    await showWritten(undefined)
    expect(state.sent).not.toHaveBeenCalled()

    //// Neoffice — the row itself is turned by the switch's own effect (client/optimisticReads.ts), not here.
    await showWritten('acc|b')
    expect(state.sent.mock.calls).toEqual([['update', { account: 'acc', id: 'b', visible: true }]])
  })
})
