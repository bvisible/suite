import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { nextTick, reactive } from 'vue'

import { api } from '@/api' //// Neoffice — see « who may organize ».
import { userStore } from '@/apps/calendar/stores/user'
import type { CalendarRow } from '@/apps/calendar/utils/calendars'

const server = vi.hoisted(() => {
  const calendars: CalendarRow[] = []
  //// Neoffice — what the page writes, see « which calendars are drawn ».
  const update = vi.fn(async (_door: unknown, _input: unknown) => undefined)
  //// Neoffice — of whom each list is asked, see « who may organize ».
  const asked = new Map<unknown, unknown>()
  return { calendars, update, asked }
})

vi.mock('@/api', async (original) => {
  const actual = await original<typeof import('@/api')>()
  return {
    ...actual,
    //// Neoffice — see above.
    client: { mutation: server.update },
    //// Neoffice — `input`: see above.
    useQuery: (query: unknown, input: unknown) => {
      server.asked.set(query, input)
      return reactive({
        data: query === actual.api.calendar.calendars.list ? server.calendars : undefined,
        refetch: vi.fn().mockResolvedValue(undefined),
      })
    }, //// Neoffice — a body, to keep what was asked.
  }
})

const participant = (email: string, isDefault: 0 | 1 = 0) => ({
  name: `acc|${email}`,
  id: email,
  _name: email.split('@')[0],
  email,
  default: isDefault,
  account: 'acc',
})
const identity = (email: string) => ({ name: `acc|${email}`, id: email, email })

const storeWith = (participants?: object[], identities?: object[]) => {
  const store = userStore()
  store.participantIdentities.data = participants
  store.identities.data = identities
  return store
}

describe('organizerIdentity', () => {
  beforeEach(() => setActivePinia(createPinia()))

  it('is undefined until both lists load', () => {
    expect(storeWith(undefined, undefined).organizerIdentity).toBeUndefined()
    expect(storeWith([participant('a@x.io')], undefined).organizerIdentity).toBeUndefined()
    expect(storeWith(undefined, [identity('a@x.io')]).organizerIdentity).toBeUndefined()
  })

  it('is undefined when no address is both a mail and a participant identity', () => {
    expect(storeWith([], []).organizerIdentity).toBeUndefined()
    expect(
      storeWith([participant('a@x.io')], [identity('b@x.io')]).organizerIdentity,
    ).toBeUndefined()
  })

  it('prefers the participant identity flagged default when it can send', () => {
    const store = storeWith(
      [participant('a@x.io'), participant('b@x.io', 1)],
      [identity('a@x.io'), identity('b@x.io')],
    )
    expect(store.organizerIdentity?.email).toBe('b@x.io')
  })

  it('skips a default that has no mail identity', () => {
    const store = storeWith([participant('a@x.io'), participant('b@x.io', 1)], [identity('a@x.io')])
    expect(store.organizerIdentity?.email).toBe('a@x.io')
  })

  it('falls back to the first common identity when none is flagged', () => {
    const store = storeWith(
      [participant('c@x.io'), participant('a@x.io'), participant('b@x.io')],
      [identity('b@x.io'), identity('a@x.io')],
    )
    expect(store.organizerIdentity?.email).toBe('a@x.io')
  })
})

//// Neoffice — a calendar kept in Neoffice has no mail identity, but its person organizes what they write there: without
//// that list, the event form could not be saved.
describe('who may organize', () => {
  beforeEach(() => setActivePinia(createPinia()))
  const accountAsked = (query: unknown) => {
    const input = server.asked.get(query)
    return typeof input === 'function' ? input() : input
  }

  it('is asked of a calendar kept in Neoffice too, which has no mail identity', () => {
    userStore().resolveAccount([], undefined, 'local-1')
    expect(accountAsked(api.mail.participantIdentities.list)).toEqual({ account: 'local-1' })
    expect(accountAsked(api.mail.identities.list)).toBe(false)
  })

  it('is asked of the mail account of who has one', () => {
    const account = { id: 'acc', _name: 'me@x.io', is_personal: true }
    userStore().resolveAccount([account], undefined, 'local-1')
    expect(accountAsked(api.mail.participantIdentities.list)).toEqual({ account: 'acc' })
    expect(accountAsked(api.mail.identities.list)).toEqual({ account: 'acc' })
  })
})

describe('which calendars are drawn', () => {
  const row = (name: string, extra: Partial<CalendarRow> = {}): CalendarRow => ({
    name: `acc|${name}`,
    account: 'acc',
    id: name,
    _name: name,
    default: 0,
    visible: 1,
    may_write_all: 0,
    may_delete: 0,
    ...extra,
  })
  const mine = row('mine', { may_write_all: 1, may_delete: 1 })
  const team = row('team')
  const holidays = row('h1', { name: 'external|h1', account: 'external' })
  const leave = row('leave', { name: 'frappe|leave', account: 'frappe' })

  const drawn = () =>
    Object.fromEntries((userStore().calendars.data ?? []).map((cal) => [cal.name, cal.visible]))

  beforeEach(() => {
    localStorage.clear()
    server.calendars.splice(0, Infinity, mine, team, holidays, leave)
    //// Neoffice — each test counts its own.
    server.update.mockClear()
    setActivePinia(createPinia())
  })

  //// Neoffice — upstream starts a shared calendar unticked and keeps its tick in this browser; ours is the server's word,
  //// for every screen of the person (suite/calendar/shown.py).
  it('are the ones the server says, whoever they belong to', () => {
    server.calendars.splice(0, Infinity, mine, team, { ...holidays, visible: 0 }, leave)
    expect(drawn()).toEqual({
      'acc|mine': 1,
      //// Neoffice — shown: the server's word, see above.
      'acc|team': 1,
      'external|h1': 0,
      'frappe|leave': 1,
    })
  })

  //// Neoffice — the ticks of before 24.12.2026, kept in the browser.
  it('tells the server, once, what this browser had hidden', () => {
    localStorage.setItem('calendar-shared-visibility', '{"acc|team":0,"external|h1":1}')
    expect(drawn()).toMatchObject({ 'acc|mine': 1, 'acc|team': 0, 'external|h1': 1 })
    //// Neoffice — what is hidden; a calendar is shown unless the person says otherwise.
    expect(server.update.mock.calls).toEqual([
      [expect.anything(), { account: 'acc', id: 'team', visible: false }],
    ])

    //// Neoffice — the page opened again: nothing more to say.
    server.calendars.splice(0, Infinity, mine, row('team'), holidays)
    setActivePinia(createPinia())
    expect(drawn()).toEqual({ 'acc|mine': 1, 'acc|team': 1, 'external|h1': 1 })
    expect(server.update).toHaveBeenCalledTimes(1)
  })
})
