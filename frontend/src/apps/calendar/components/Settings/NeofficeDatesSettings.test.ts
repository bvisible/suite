//// Neoffice — added file (no upstream equivalent): the lists of dates of Neoffice in the settings.
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { createApp, defineComponent, h, nextTick, reactive } from 'vue'

import { requireTestElement } from '@/platform/testing/dom'

import NeofficeDatesSettings from './NeofficeDatesSettings.vue'

const store = vi.hoisted(() => {
  const data: unknown[] = []
  return {
    accountId: 'mine',
    datesChanged: 0,
    calendars: { data, refetch: vi.fn(async () => undefined) },
  }
})
const update = vi.hoisted(() => vi.fn(async (_door: unknown, _input: unknown) => undefined))
const request = vi.hoisted(() => vi.fn(async (_call: unknown) => undefined))

vi.mock('@/api', () => ({
  api: { calendar: { calendars: { update: 'update' } } },
  client: { mutation: update },
}))
vi.mock('@/apps/calendar/stores/user', () => ({ userStore: () => store }))
vi.mock('@/apps/calendar/utils/color', () => ({ eventColor: (color: string) => color }))
vi.mock('frappe-ui', () => ({
  frappeRequest: request,
  toast: { error: vi.fn(), success: vi.fn() },
  SettingsHeader: defineComponent({
    props: { title: { type: String, default: '' } },
    setup:
      (props, { slots }) =>
      () =>
        h('header', [h('h1', props.title), slots.actions?.()]),
  }),
  SettingsBody: defineComponent({
    setup:
      (_, { slots }) =>
      () =>
        h('main', slots.default?.()),
  }),
  Switch: defineComponent({
    props: { modelValue: Boolean },
    emits: ['update:modelValue'],
    setup:
      (props, { emit, attrs }) =>
      () =>
        h('button', {
          ...attrs,
          role: 'switch',
          'aria-checked': String(props.modelValue),
          onClick: () => emit('update:modelValue', !props.modelValue),
        }),
  }),
  TabButtons: defineComponent({
    props: {
      options: { type: Array<{ label: string; value: string }>, default: () => [] },
      modelValue: { type: String, default: '' },
    },
    emits: ['update:modelValue'],
    setup:
      (props, { emit }) =>
      () =>
        props.options.map((option) =>
          h(
            'button',
            {
              role: 'radio',
              'aria-checked': String(option.value === props.modelValue),
              onClick: () => emit('update:modelValue', option.value),
            },
            option.label,
          ),
        ),
  }),
}))

const list = (name: string, extra: Record<string, unknown> = {}) => ({
  name: `mine|erp:${name}`,
  account: 'mine',
  id: `erp:${name}`,
  _name: name,
  visible: 1,
  virtual: 1,
  empty: 0,
  scope: 'mine',
  scoped: 1,
  ...extra,
})

const asWritten = (message: string) => message
let app: ReturnType<typeof createApp>
const root = document.createElement('div')
function mount() {
  root.replaceChildren()
  app = createApp(NeofficeDatesSettings)
  app.config.globalProperties.__ = asWritten
  app.mount(root)
}
const button = (name: string, by = 'aria-label') =>
  requireTestElement(
    Array.from(root.querySelectorAll('button')).find((one) =>
      by === 'text' ? one.textContent === name : one.getAttribute(by) === name,
    ),
    HTMLButtonElement,
  )

beforeEach(() => {
  window.__ = asWritten
  store.datesChanged = 0
  store.calendars.data = reactive([
    { ...list('Personal'), virtual: 0 },
    list('Tasks'),
    list('Leaves', { visible: 0 }),
    list('Quotations', { visible: 0, empty: 1 }),
  ])
  vi.clearAllMocks()
})
afterEach(() => app.unmount())

it('shows every list of dates with its switch, those without a date included, and no calendar', () => {
  mount()
  const rows = Array.from(root.querySelectorAll('li')).map((row) => [
    row.querySelector('[role=switch]')?.getAttribute('aria-label'),
    row.querySelector('[role=switch]')?.getAttribute('aria-checked'),
    row.textContent?.includes('No date yet'),
  ])
  expect(rows).toEqual([
    ['Tasks', 'true', false],
    ['Leaves', 'false', false],
    ['Quotations', 'false', true],
  ])
})

it('switches a list on, and has the calendar ask for its dates', async () => {
  mount()
  button('Leaves').click()
  await nextTick()
  expect(button('Leaves').getAttribute('aria-checked')).toBe('true')
  expect(update).toHaveBeenCalledWith('update', {
    account: 'mine',
    id: 'erp:Leaves',
    visible: true,
  })
  await nextTick()
  expect(store.datesChanged).toBe(1)
})

it('says whose dates they are where the person may choose, and nowhere else', async () => {
  mount()
  expect(button('My dates', 'text').getAttribute('aria-checked')).toBe('true')
  button('Everyone’s dates', 'text').click()
  expect(request).toHaveBeenCalledWith({
    url: 'suite.calendar.sources.set_calendar_scope',
    params: { account: 'mine', scope: 'all' },
  })
  app.unmount()

  store.calendars.data = reactive([list('Tasks', { scoped: 0 })])
  mount()
  expect(root.textContent).not.toContain('My dates')
})
