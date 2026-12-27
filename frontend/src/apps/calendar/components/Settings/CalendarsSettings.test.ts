import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { createApp, defineComponent, h, nextTick, reactive } from 'vue'

import { requireTestElement } from '@/platform/testing/dom'

import CalendarsSettings from './CalendarsSettings.vue'

interface MenuOption {
  label: string
  condition?: () => boolean
  onClick: () => void
}

interface Fakes {
  calendars: Record<string, unknown>[]
  refetch: () => Promise<void> //// Neoffice — the page asks for the list again when it opens.
}

const state = vi.hoisted((): Fakes => ({ calendars: [], refetch: vi.fn(async () => {}) }))
vi.mock('@/apps/calendar/stores/user', () => ({
  userStore: () => ({
    accountId: 'personal',
    //// Neoffice — the names of the accounts, for whose a shared calendar is.
    userResource: { data: { all_accounts: [{ id: 'team', _name: 'Head office' }] } },
    calendars: {
      get data() {
        return state.calendars
      },
      refetch: state.refetch, //// Neoffice — see Fakes.
    },
  }),
}))
vi.mock('@/apps/calendar/utils', async (original) => ({
  ...(await original<typeof import('@/apps/calendar/utils')>()),
  raiseToast: vi.fn(),
}))
vi.mock('@/apps/calendar/utils/color', () => ({ eventColor: () => 'green' }))
vi.mock('@/apps/calendar/components/Modals/CalendarModal.vue', () => ({
  default: defineComponent({
    props: { modelValue: Boolean, calendar: { type: Object, default: undefined } },
    emits: ['delete'],
    setup(props, { emit }) {
      return () => {
        if (!props.modelValue) {
          return null
        }

        return h('dialog', [
          `Edit ${props.calendar?._name}`,
          h('button', { onClick: () => emit('delete') }, 'Delete'),
        ])
      }
    },
  }),
}))
vi.mock('@/platform/feedback', () => ({
  Dropdown: defineComponent(
    (props: { options: MenuOption[] }, { slots }) =>
      () => {
        const offered = props.options.filter((option) => option.condition?.() ?? true)
        return h('menu', [
          slots.default?.(),
          offered.map((option) => h('li', { onClick: option.onClick }, option.label)),
        ])
      },
    { props: ['options'] },
  ),
  failureLine: (error: Error | null) => error?.message,
}))
vi.mock('@/apps/calendar/components/Modals/DeleteCalendarModal.vue', () => ({
  default: defineComponent({
    props: { modelValue: Boolean, calendar: { type: Object, default: undefined } },
    setup(props) {
      return () => {
        if (!props.modelValue) {
          return null
        }

        return h('dialog', `Delete ${props.calendar?._name}?`)
      }
    },
  }),
}))
//// Neoffice — the sharing window has its own test (ShareCalendarModal.test.ts).
vi.mock('@/apps/calendar/components/Modals/ShareCalendarModal.vue', () => ({
  default: defineComponent({
    props: { modelValue: Boolean, calendar: { type: Object, default: undefined } },
    setup: (props) => () => props.modelValue && h('dialog', `Share ${props.calendar?._name}`),
  }),
}))
//// Neoffice — the switch of any calendar is the server's (useCalendarActions.ts), upstream kept this one in the browser.
vi.mock('@/api', () => ({
  api: { calendar: { calendars: {} }, suite: { frappeAccount: { get: {} } } },
  client: { mutation: vi.fn(async () => undefined) },
  useQuery: () => ({ data: undefined }),
}))
vi.mock('frappe-ui', () => ({
  toast: { create: vi.fn() },
  Badge: { render: () => null },
  ErrorMessage: defineComponent({
    props: { message: { type: String, default: undefined } },
    setup(props) {
      return () => props.message && h('p', { role: 'alert' }, props.message)
    },
  }),
  SettingsHeader: { render: () => null },
  SettingsBody: defineComponent({
    setup(_, { slots }) {
      return () => h('main', slots.default?.())
    },
  }),
  Button: defineComponent({
    props: { label: { type: String, default: '' } },
    setup(props) {
      return () => h('button', props.label)
    },
  }),
  Dialog: defineComponent({
    props: {
      open: Boolean,
      title: { type: String, default: '' },
      actions: { type: Array<{ label: string; onClick: () => void }>, default: () => [] },
    },
    setup(props, { slots }) {
      return () => {
        if (!props.open) {
          return null
        }

        const actionButtons = props.actions.map((action) =>
          h('button', { onClick: action.onClick }, action.label),
        )
        return h('dialog', { 'aria-label': props.title }, [slots.default?.(), actionButtons])
      }
    },
  }),
  FormControl: defineComponent({
    props: {
      modelValue: { type: [String, Boolean], default: '' },
      label: { type: String, default: '' },
      error: { type: String, default: undefined },
    },
    emits: ['update:modelValue'],
    setup(props, { emit }) {
      return () => [
        h('input', {
          'aria-label': props.label,
          value: props.modelValue,
          onInput: (event: Event) =>
            emit('update:modelValue', requireTestElement(event.target, HTMLInputElement).value),
        }),
        props.error && h('p', { role: 'alert' }, props.error),
      ]
    },
  }),
  SettingsRow: defineComponent({
    props: { title: { type: String, default: '' } },
    setup(props, { slots }) {
      return () => h('section', [props.title, slots.default?.()])
    },
  }),
}))

function shown(message: string, named?: unknown) {
  const values = [named].flat()

  return message.replace(/\{(\d+)\}/g, (_, index) => String(values[Number(index)]))
}

let app: ReturnType<typeof createApp>
function mount() {
  const root = document.createElement('div')
  app = createApp(CalendarsSettings)
  app.config.globalProperties.__ = shown
  app.config.errorHandler = vi.fn()
  app.mount(root)
  return root
}

async function press(within: HTMLElement, label: string) {
  const button = Array.from(within.querySelectorAll('button')).find(
    (candidate) => candidate.textContent === label,
  )
  requireTestElement(button, HTMLButtonElement).click()
  await nextTick()
}

function calendarRow(root: HTMLElement, name: string) {
  const title = Array.from(root.querySelectorAll('span')).find((span) => span.textContent === name)
  //// Neoffice — from the row's button: the row also says whose the calendar is, so its text is more than the name.
  return requireTestElement(title?.closest('button')?.parentElement, HTMLElement)
}

function rowButton(row: HTMLElement) {
  return requireTestElement(row.querySelector('button'), HTMLButtonElement)
}

function listCalendars() {
  const own = { account: 'personal', color: null, visible: 1 }
  state.calendars = reactive([
    {
      ...own,
      name: 'personal|a',
      id: 'a',
      _name: 'Work',
      default: 1,
      may_write_all: 1,
      may_delete: 1,
    },
    {
      ...own,
      name: 'personal|b',
      id: 'b',
      _name: 'Holidays',
      default: 0,
      may_write_all: 1,
      may_delete: 1,
    },
    {
      ...own,
      name: 'team|c',
      account: 'team',
      id: 'c',
      _name: 'Company',
      default: 0,
      may_write_all: 0,
      may_delete: 0,
    },
  ])
}

beforeEach(() => {
  window.__ = shown
  state.calendars = []
})
afterEach(() => app.unmount())

it('opens a calendar you can edit from its row, and leaves a read-only one closed', async () => {
  listCalendars()
  const root = mount()
  expect(rowButton(calendarRow(root, 'Company')).disabled).toBe(true)
  rowButton(calendarRow(root, 'Holidays')).click()
  await nextTick()
  expect(root.querySelector('dialog')?.textContent).toContain('Edit Holidays')
})
it('hides a read-only calendar from its menu, then offers to show it again', async () => {
  listCalendars()
  const root = mount()
  const menu = () => Array.from(calendarRow(root, 'Company').querySelectorAll('li'))
  expect(menu().map((line) => line.textContent)).toEqual(['Hide'])
  //// Neoffice — the server keeps the switch of every calendar, a read-only one's included: the client turns the row
  //// (client/optimisticReads.ts), which upstream kept in this browser.
  state.calendars[2].visible = 0
  app.unmount()
  expect(
    Array.from(calendarRow(mount(), 'Company').querySelectorAll('li')).map(
      (line) => line.textContent,
    ),
  ).toEqual(['Show'])
})
it('asks about deleting the calendar whose edit dialog Delete was pressed in', async () => {
  listCalendars()
  const root = mount()
  rowButton(calendarRow(root, 'Holidays')).click()
  await nextTick()
  await press(requireTestElement(root.querySelector('dialog'), HTMLElement), 'Delete')
  const open = Array.from(root.querySelectorAll('dialog')).map((dialog) => dialog.textContent)
  expect(open).toEqual(['Delete Holidays?'])
})
//// Neoffice — sharing, upstream has no screen for it.
it('shares a calendar of one’s own from its row, and no other', async () => {
  listCalendars()
  state.calendars.push({
    ...state.calendars[2],
    name: 'marie|d',
    account: 'marie',
    id: 'd',
    _name: 'Sales',
    may_write_all: 1,
    owner_name: 'Marie',
  })
  const root = mount()
  await nextTick()
  const sharing = Array.from(root.querySelectorAll('button'))
    .filter((button) => button.textContent === 'Share')
    .map((button) => button.parentElement?.querySelector('span.truncate')?.textContent)
  expect(sharing).toEqual(['Work', 'Holidays'])
  //// A colleague's calendar one may write in is not renamed from here either.
  expect(rowButton(calendarRow(root, 'Sales')).disabled).toBe(true)

  await press(calendarRow(root, 'Holidays'), 'Share')
  expect(root.querySelector('dialog')?.textContent).toBe('Share Holidays')
})
//// Neoffice — the headings of the page, those from outside apart, and in words whose each is and who sees it.
it('lists mine, those shared with me and those from outside apart, and says who sees each', async () => {
  listCalendars()
  state.calendars.push(
    {
      ...state.calendars[2],
      name: 'external|g',
      account: 'external',
      id: 'g',
      _name: 'Gmail',
    },
    { ...state.calendars[0], name: 'personal|erp:t', id: 'erp:t', _name: 'Tasks', virtual: 1 },
  )
  //// Neoffice — the list is asked again when the page opens.
  vi.mocked(state.refetch).mockClear()
  const root = mount()
  await nextTick()
  expect(state.refetch).toHaveBeenCalledOnce() //// When one from outside was last read, as of now.
  const sections = Array.from(root.querySelectorAll('section')).map((section) => [
    section.querySelector('h2')?.textContent,
    Array.from(section.querySelectorAll('button span.truncate')).map((name) => name.textContent),
  ])
  expect(sections).toEqual([
    //// Neoffice — our headings, where upstream has « My calendars » and « Shared calendars ».
    ['Mine', ['Work', 'Holidays']],
    ['Shared with me', ['Company']],
    ['From outside', ['Gmail']],
  ])
  //// Neoffice — in words, at the end of the row.
  expect(calendarRow(root, 'Work').textContent).toContain('Only you')
  state.calendars[0].share_with = [{ _name: 'Paul Exemple', may_write_all: 1 }]
  await nextTick()
  expect(calendarRow(root, 'Work').textContent).toContain('Paul Exemple modifies it')
  expect(calendarRow(root, 'Company').textContent).toContain('From Head office, to read')
  expect(calendarRow(root, 'Gmail').textContent).toContain('To read')
})
