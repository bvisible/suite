//// Neoffice — added file (no upstream equivalent): the settings page of the calendars of Google, Outlook and Apple.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createApp, defineComponent, h, reactive } from 'vue'

import type { CalendarRow } from '@/apps/calendar/utils/calendars'
import { requireTestElement } from '@/platform/testing/dom'

import OutsideCalendarsSettings from './OutsideCalendarsSettings.vue'

interface Option {
  label: string
  condition?: () => boolean
  onClick: () => void
}

const store = vi.hoisted(() => ({
  accountId: 'mine',
  datesChanged: 0,
  calendars: { data: new Array<unknown>(), refetch: vi.fn(async () => undefined) },
  userResource: { data: { all_accounts: [] } },
}))
const server = vi.hoisted(() => ({
  answers: new Map<string, unknown>(),
  sent: new Array<{ url: string; params: unknown }>(),
}))
const toasts = vi.hoisted(() => new Array<string>())

vi.mock('@/api', () => ({ api: { calendar: { calendars: {} } }, client: { mutation: vi.fn() } }))
vi.mock('@/apps/calendar/stores/user', () => ({ userStore: () => store }))
vi.mock('@/apps/calendar/utils', () => ({ raiseToast: (message: string) => toasts.push(message) }))
vi.mock('@/apps/calendar/utils/color', () => ({ eventColor: () => 'green' }))
vi.mock('@/apps/calendar/components/Settings/PrivateAddress.vue', () => ({
  default: { render: () => h('aside', 'My private address') },
}))
const windowNamed = vi.hoisted(() => (said: (props: Record<string, unknown>) => string) => ({
  props: ['modelValue', 'calendar', 'service'],
  setup: (props: Record<string, unknown>) => () => (props.modelValue ? said(props) : null),
}))
vi.mock('@/apps/calendar/components/Modals/AddOutsideCalendarModal.vue', () => ({
  //// SAFETY: a service of outsideServices, which this page hands over.
  default: windowNamed((props) => `Window: ${(props.service as { title: string }).title}`),
}))
vi.mock('@/apps/calendar/components/Modals/CalendarModal.vue', () => ({
  //// SAFETY: a row of the list, which this page hands over.
  default: windowNamed((props) => `Window: edit ${(props.calendar as CalendarRow)._name}`),
}))
vi.mock('@/apps/calendar/components/Modals/DeleteCalendarModal.vue', () => ({
  //// SAFETY: a row of the list, which this page hands over.
  default: windowNamed((props) => `Window: remove ${(props.calendar as CalendarRow)._name}`),
}))
vi.mock('@/platform/settings/SettingsPage.vue', () => ({
  default: defineComponent((_, { slots }) => () => [
    h('header', slots.actions?.()),
    slots.default?.(),
  ]),
}))
vi.mock('@/platform/feedback/AdaptiveDropdown.vue', () => ({
  default: defineComponent(
    (props: { options: Option[] }) => () =>
      h(
        'menu',
        props.options
          .filter((option) => option.condition?.() ?? true)
          .map((option) => h('li', { onClick: option.onClick }, option.label)),
      ),
    { props: ['options'] },
  ),
}))
vi.mock('frappe-ui', () => ({
  frappeRequest: async ({ url, params }: { url: string; params: unknown }) => {
    server.sent.push({ url, params })
    const answer = server.answers.get(url)
    if (answer instanceof Error) throw answer
    return answer
  },
  Badge: { render: () => null },
  Button: { render: () => null },
  Tooltip: { render: () => null },
}))

const flush = () => new Promise((done) => setTimeout(done))
const METHOD = 'suite.calendar.outside.'
const gmail = (extra: Partial<CalendarRow> = {}): CalendarRow => ({
  name: 'external|g',
  account: 'external',
  id: 'g',
  _name: 'Gmail',
  color_light: '#3f7d58',
  default: 0,
  visible: 1,
  may_write_all: 0,
  may_delete: 1,
  outside: { service: 'Google', read_at: new Date().toISOString(), trouble: '' },
  ...extra,
})

let app: ReturnType<typeof createApp>
let root: HTMLElement
async function open(rows: CalendarRow[] = [], services: unknown = ['Google', 'Outlook']) {
  store.calendars.data = reactive(rows)
  server.answers.set(`${METHOD}get_services`, services)
  root = document.createElement('div')
  app = createApp(OutsideCalendarsSettings)
  app.mount(root)
  await flush()
}
const offered = (within: string) =>
  [...root.querySelectorAll(`${within} li`)].map((line) => line.textContent)
async function choose(within: string, label: string) {
  const line = [...root.querySelectorAll(`${within} li`)].find((li) => li.textContent === label)
  requireTestElement(line, HTMLLIElement).click()
  await flush()
}

beforeEach(() => {
  window.__ = (text: string, values?: unknown) =>
    text.replace(/\{(\d+)\}/g, (_, index) => String([values].flat()[Number(index)]))
})
afterEach(() => {
  app.unmount()
  server.answers.clear()
  server.sent.length = toasts.length = 0
  store.datesChanged = 0
  store.calendars.refetch.mockClear()
})

describe('the calendars of Google, Outlook and Apple in the settings', () => {
  it('offers the services the server reads, each with its own window', async () => {
    await open()
    expect(offered('header')).toEqual(['Google', 'Outlook'])
    expect(root.textContent).toContain('No calendar yet.')
    await choose('header', 'Outlook')
    expect(root.textContent).toContain('Window: Add your Outlook calendar')
  })

  it('offers nothing to add where no application reads them, and keeps the address of my own', async () => {
    await open([], [])
    expect(offered('header')).toEqual([])
    expect(root.textContent).toBe('My private address')
  })

  it('says so when the server does not answer what can be added, and keeps the calendars there are', async () => {
    await open([gmail()], Object.assign(new Error('refused'), { messages: ['Too many requests'] }))
    expect(toasts).toEqual(['Too many requests'])
    expect(offered('header')).toEqual([])
    expect(root.textContent).toContain('Gmail')
  })

  it('says when each was read, asking the list again for it', async () => {
    await open([gmail(), { ...gmail(), name: 'mine|a', account: 'mine', _name: 'Personal' }])
    expect(store.calendars.refetch).toHaveBeenCalledOnce()
    expect(root.textContent).toContain('GmailTo read, read again just now')
    expect(root.textContent).not.toContain('Personal')
  })

  it('says why one is not read any more', async () => {
    const outside = { service: 'Google', read_at: null, trouble: 'This address was not found.' }
    await open([gmail({ outside })])
    expect(root.textContent).toContain('Not read yet')
    expect(root.textContent).toContain('This address was not found.')
  })

  it('names, colours, reads again and removes a calendar from its row', async () => {
    await open([gmail()])
    expect(offered('section')).toEqual(['Edit', 'Read again now', 'Hide', 'Remove'])
    await choose('section', 'Edit')
    expect(root.textContent).toContain('Window: edit Gmail')
    await choose('section', 'Remove')
    expect(root.textContent).toContain('Window: remove Gmail')
  })

  it('reads one again at once, and says what stopped it', async () => {
    await open([gmail()])
    const url = `${METHOD}read_again`
    server.answers.set(url, { service: 'Google', read_at: null, trouble: '' })
    await choose('section', 'Read again now')
    expect(server.sent.at(-1)).toEqual({ url, params: { calendar: 'g' } })
    expect(store.datesChanged).toBe(1)
    server.answers.set(url, { service: 'Google', read_at: null, trouble: 'Not found.' })
    await choose('section', 'Read again now')
    server.answers.set(
      url,
      Object.assign(new Error('refused'), { messages: ['Too many requests'] }),
    )
    await choose('section', 'Read again now')
    expect(toasts).toEqual(['Calendar up to date', 'Not found.', 'Too many requests'])
  })
})
