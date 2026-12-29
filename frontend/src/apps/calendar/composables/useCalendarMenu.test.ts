//// Neoffice — added file (no upstream equivalent): the calendars in the Neoffice menu (useCalendarMenu.ts).
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { reactive, ref } from 'vue'

import { useBookingList } from '@/apps/calendar/composables/bookingList'
import { useBookingPageForm } from '@/apps/calendar/composables/bookingPageForm'
import { useCalendarMenu } from '@/apps/calendar/composables/useCalendarMenu'
import type { CalendarRow } from '@/apps/calendar/utils/calendars'
import { settingsTab, showSettings } from '@/platform/settings'

const store = vi.hoisted(() => {
  const data: unknown[] = []
  return {
    accountId: 'mine',
    datesChanged: 0,
    hasMailbox: false,
    calendars: { data, refetch: vi.fn(async () => undefined) },
    userResource: { data: { all_accounts: [{ id: 'team', _name: 'Team mailbox' }] } },
  }
})
const update = vi.hoisted(() => vi.fn(async (_door: unknown, _input: unknown) => undefined))
const request = vi.hoisted(() => vi.fn(async (_call: unknown) => undefined))

vi.mock('@/api', () => ({
  api: { calendar: { calendars: { update: 'update' } } },
  client: { mutation: update },
}))
vi.mock('@/apps/calendar/stores/user', () => ({ userStore: () => store }))
const made = vi.hoisted(() => {
  const pages: unknown[] = []
  return { pages, read: true }
})
vi.mock('@/apps/calendar/composables/bookingPages', () => ({
  useBookingPages: () => ({
    pages: made.read ? { data: made.pages } : {},
    isOn: (page: { enabled: boolean }) => page.enabled,
  }),
}))
vi.mock('frappe-ui', () => ({
  frappeRequest: request,
  toast: { error: vi.fn(), success: vi.fn() },
}))

const cal = (id: string, extra: Partial<CalendarRow> = {}): CalendarRow => ({
  name: `${extra.account ?? 'mine'}|${id}`,
  account: 'mine',
  id,
  _name: id,
  default: 0,
  visible: 1,
  may_write_all: 1,
  may_delete: 1,
  ...extra,
})
const list = (id: string, extra: Partial<CalendarRow> = {}) =>
  cal(`erp:${id}`, { _name: id, virtual: 1, may_write_all: 0, may_delete: 0, ...extra })

const folded = ref<string[]>([])
const menu = (isPhone = false) =>
  useCalendarMenu(
    {
      label: (calendar) => calendar._name,
      color: (calendar) => `color of ${calendar._name}`,
    },
    folded,
    () => isPhone,
  )

const flush = () => new Promise((done) => setTimeout(done))

beforeEach(() => {
  store.calendars.data = reactive([])
  store.datesChanged = 0
  store.hasMailbox = false
  made.pages = []
  made.read = true
  folded.value = []
  showSettings.value = false
  settingsTab.value = undefined
  vi.clearAllMocks()
})

describe('the calendars in the Neoffice menu', () => {
  it("lists one's own, those shared with me and those from outside together, one mark a row", () => {
    store.calendars.data = [
      cal('Personal'),
      cal('Board', { share_with: [{ _name: '' }] }),
      cal('Sales', { account: 'marie', owner_name: 'Marie', may_write_all: 0 }),
      cal('Workshop', { account: 'paul', owner_name: 'Paul' }),
      cal('Desk', { account: 'team' }),
      cal('Gmail', { account: 'external', may_write_all: 0, visible: 0 }),
    ]
    const [mine, ...rest] = menu().nav.value
    expect(rest).toEqual([])
    expect(mine.label).toBe('My calendars')
    expect(
      mine.items.map((item) => [item.label, !!item.dim, item.readOnlyTitle ?? item.sharedTitle]),
    ).toEqual([
      ['Personal', false, undefined],
      ['Board', false, 'Shared with 1 person'],
      ['Sales', false, 'From Marie, to read'],
      ['Workshop', false, 'From Paul'],
      ['Desk', false, 'From Team mailbox'],
      ['Gmail', true, 'To read'],
    ])
    expect(mine.items.map((item) => [!!item.readOnly, !!item.shared, !!item.onGear])).toEqual([
      [false, false, false],
      [false, true, false],
      [true, false, false],
      [false, true, false],
      [false, true, false],
      [true, false, false],
    ])
  })

  it('warns on a calendar from outside that has not been read for an hour, and says why', () => {
    const outside = (minutes: number, trouble = '') => ({
      service: 'Google',
      read_at: new Date(Date.now() - minutes * 60_000).toISOString(),
      trouble,
    })
    const followed = { account: 'external', may_write_all: 0 as const }
    store.calendars.data = [
      cal('Read', { ...followed, outside: outside(5) }),
      cal('Missed once', { ...followed, outside: outside(20, 'Not found.') }),
      cal('Gone', { ...followed, outside: outside(180, 'Not found.') }),
    ]
    expect(
      menu().nav.value[0].items.map((item) => [item.badge, item.readOnly, item.readOnlyTitle]),
    ).toEqual([
      [undefined, true, 'To read'],
      [undefined, true, 'Not found.'],
      ['!', true, 'Not found.'],
    ])
  })

  it('has one gear, at the head of the list, which opens the settings of the calendars', () => {
    store.calendars.data = [cal('Personal')]
    const [mine] = menu().nav.value
    expect(mine.gearTitle).toBe('Calendar settings')
    mine.onGear?.()
    expect([showSettings.value, settingsTab.value]).toEqual([true, 'calendar.calendars'])
  })

  it('asks to hide a shown calendar and to show a hidden one, with a click on its row', async () => {
    const row = reactive(cal('Personal'))
    store.calendars.data = [row]
    menu().nav.value[0].items[0].onClick?.()
    expect(update).toHaveBeenCalledWith('update', {
      account: 'mine',
      id: 'Personal',
      visible: false,
    })

    //// The row itself is turned by the client, before the answer, and back when it failed (client/optimisticReads.ts).
    row.visible = 0
    update.mockRejectedValueOnce(new Error('offline'))
    menu().nav.value[0].items[0].onClick?.()
    expect(update).toHaveBeenLastCalledWith('update', {
      account: 'mine',
      id: 'Personal',
      visible: true,
    })
    await flush()
  })

  it('folds the dates of Neoffice away, and says how many of them are shown', () => {
    store.calendars.data = [
      cal('Personal'),
      list('Tasks'),
      list('Leaves', { visible: 0 }),
      list('Birthdays', { visible: 0 }),
      list('Quotations', { empty: 1 }),
    ]
    const dates = () => menu().nav.value[1]
    expect([dates().label, dates().count, dates().collapsed]).toEqual([
      'Dates of Neoffice',
      '1 of 3',
      false,
    ])
    expect(dates().items.map((item) => item.label)).toEqual(['Tasks', 'Leaves', 'Birthdays'])

    dates().onToggle?.()
    expect(folded.value).toEqual(['erp'])
    expect(dates().collapsed).toBe(true)
    dates().onToggle?.()
    expect(folded.value).toEqual([])
  })

  it('ends the dates on whose they are, where the person may choose', async () => {
    store.calendars.data = [list('Tasks', { scope: 'mine', scoped: 1 })]
    const last = menu().nav.value[1].items.at(-1)
    expect(last?.label).toBe('My dates')

    last?.onClick?.()
    await flush()
    expect(request).toHaveBeenCalledWith({
      url: 'suite.calendar.sources.set_calendar_scope',
      params: { account: 'mine', scope: 'all' },
    })
    expect(store.datesChanged).toBe(1)
  })

  it('asks for the entries again once a list of dates is shown, not when it is hidden', async () => {
    const leaves = reactive(list('Leaves', { visible: 0 }))
    store.calendars.data = [leaves]
    const click = () => menu().nav.value[1].items[0].onClick?.()

    click()
    await flush()
    expect(store.datesChanged).toBe(1)
    leaves.visible = 1
    click()
    await flush()
    expect(store.datesChanged).toBe(1)
  })
})

describe('the booking pages in the Neoffice menu', () => {
  const page = (title: string, enabled = true) => ({ name: `page of ${title}`, title, enabled })
  const section = (isPhone = false) =>
    menu(isPhone).nav.value.find(({ label }) => label === 'Booking pages')

  it('offers a first page, under the calendars, to who has a mailbox to take bookings in', () => {
    expect(section()).toBeUndefined()
    store.hasMailbox = true
    store.calendars.data = [cal('Personal'), list('Task')]
    expect(menu().nav.value.map(({ label }) => label)).toEqual([
      'My calendars',
      'Booking pages',
      'Dates of Neoffice',
    ])
    expect(section()?.items.map(({ label }) => label)).toEqual(['New booking page'])
    section()?.items[0].onClick?.()
    expect(useBookingPageForm().open.value).toBe(true)
    expect(useBookingPageForm().page.value).toBeUndefined()
  })

  it('lists the pages made, says which is off, and opens the bookings or the form of each', () => {
    store.hasMailbox = true
    const [visit, call] = [page('Site visit'), page('Intro call', false)]
    made.pages = [visit, call]
    const items = section()!.items
    expect(items.map(({ label, badge }) => [label, badge])).toEqual([
      ['Site visit', undefined],
      ['Intro call', 'Off'],
      ['New booking page', undefined],
    ])
    items[0].onClick?.()
    expect([useBookingList().open.value, useBookingList().page.value]).toEqual([true, visit])
    items[1].onGear?.()
    expect(useBookingPageForm().page.value).toEqual(call)
  })

  it('folds, and keeps the pages of who has no mailbox any more without offering another', () => {
    made.pages = [page('Site visit')]
    expect(section()?.items.map(({ label }) => label)).toEqual(['Site visit'])
    section()?.onToggle?.()
    expect([section()?.collapsed, folded.value]).toEqual([true, ['booking-pages']])
  })

  it('says nothing before the pages are read, nor on a phone, whose own sheet lists them', () => {
    store.hasMailbox = true
    expect(section(true)).toBeUndefined()
    made.read = false
    expect(section()).toBeUndefined()
  })
})
