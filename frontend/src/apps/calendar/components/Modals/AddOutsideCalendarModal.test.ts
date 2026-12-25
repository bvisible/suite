//// Neoffice — added file (no upstream equivalent): adding one's calendar of Google, Outlook or Apple by its private address.
//// The address is a password: it goes to the server once, and nothing on the page shows or keeps it.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createApp, defineComponent, h, nextTick, ref } from 'vue'

import { outsideServices } from '@/apps/calendar/utils/outsideCalendars'
import { requireTestElement } from '@/platform/testing/dom'

import AddOutsideCalendarModal from './AddOutsideCalendarModal.vue'

const ADDRESS = 'https://calendar.example.org/ical/private-0123/basic.ics'
const server = vi.hoisted(() => ({
  answer: vi.fn(async (_call: { url: string; params: unknown }): Promise<unknown> => undefined),
  toasts: new Array<string>(),
}))
const store = vi.hoisted(() => ({
  accountId: 'local-1',
  datesChanged: 0,
  calendars: { refetch: vi.fn(async () => undefined) },
}))

vi.mock('@/apps/calendar/stores/user', () => ({ userStore: () => store }))
vi.mock('@/apps/calendar/utils', () => ({
  raiseToast: (message: string) => server.toasts.push(message),
}))
vi.mock('@/platform/feedback/AdaptiveDialog.vue', () => ({
  default: defineComponent({
    props: { open: Boolean, title: { type: String, default: '' }, actions: { type: Array } },
    emits: ['update:open'],
    setup(props, { slots, emit }) {
      const close = () => emit('update:open', false)
      return () =>
        props.open &&
        h('dialog', { 'aria-label': props.title }, [
          slots.title?.(),
          slots.default?.(),
          //// SAFETY: the actions of AddOutsideCalendarModal, the one component mounted here.
          (
            props.actions as {
              label: string
              disabled?: boolean
              loading?: boolean
              onClick: (context: { close: () => void }) => void
            }[]
          ).map((action) =>
            h(
              'button',
              {
                disabled: action.disabled,
                'aria-busy': action.loading,
                onClick: () => action.onClick({ close }),
              },
              action.label,
            ),
          ),
        ])
    },
  }),
}))
vi.mock('frappe-ui', () => ({
  frappeRequest: server.answer,
  Button: defineComponent(
    (props: { label: string; href: string }) => () => h('a', { href: props.href }, props.label),
    { props: ['label', 'href'] },
  ),
  TextInput: defineComponent({
    inheritAttrs: false,
    props: { modelValue: { type: String, default: '' } },
    emits: ['update:modelValue'],
    setup: (props, { attrs, emit }) => {
      return () =>
        h('input', {
          ...attrs,
          value: props.modelValue,
          onInput: (event: Event) =>
            emit('update:modelValue', requireTestElement(event.target, HTMLInputElement).value),
        })
    },
  }),
}))

const flush = () => new Promise((done) => setTimeout(done))
const show = ref(false)
let app: ReturnType<typeof createApp>
let root: HTMLElement

const field = () => requireTestElement(root.querySelector('input'), HTMLInputElement)
const button = (label: string) =>
  requireTestElement(
    [...root.querySelectorAll('button')].find((each) => each.textContent === label),
    HTMLButtonElement,
  )
async function paste(text: string) {
  field().value = text
  field().dispatchEvent(new Event('input'))
  await nextTick()
}

beforeEach(async () => {
  window.__ = (text: string) => text
  root = document.createElement('div')
  app = createApp({
    setup: () => () =>
      h(AddOutsideCalendarModal, {
        modelValue: show.value,
        service: outsideServices()[0],
        'onUpdate:modelValue': (value?: boolean) => (show.value = !!value),
      }),
  })
  app.mount(root)
  show.value = true
  await nextTick()
})
afterEach(() => {
  app.unmount()
  show.value = false
  server.answer.mockReset()
  server.toasts.length = 0
  store.datesChanged = 0
  store.calendars.refetch.mockClear()
})

describe('adding a calendar from outside', () => {
  it('says where the address is, step by step, and hides it as it is pasted', async () => {
    expect(root.querySelector('h3')?.textContent).toBe('Add your Google calendar')
    expect([...root.querySelectorAll('li > span')].map((number) => number.textContent)).toEqual([
      '1',
      '2',
      '3',
      '4',
    ])
    expect(root.querySelector('li a')?.getAttribute('href')).toBe(
      'https://calendar.google.com/calendar/u/0/r/settings',
    )
    expect(field().classList).toContain('neo-cal-secret')
    expect(field().getAttribute('autocomplete')).toBe('off')
    expect(root.querySelector(`label[for="${field().id}"]`)?.textContent?.trim()).toBe(
      'Paste the address here.',
    )
    expect(button('Add').disabled).toBe(true)
  })

  it('sends the address once, then shows the calendar in the list and on the grid', async () => {
    await paste(`  ${ADDRESS}\n`)
    button('Add').click()
    await flush()
    expect(server.answer.mock.calls).toEqual([
      [
        {
          url: 'suite.calendar.outside.follow_calendar',
          params: { account: 'local-1', service: 'Google', address: ADDRESS },
        },
      ],
    ])
    expect(show.value).toBe(false)
    expect(server.toasts).toEqual(['Calendar added'])
    expect([store.calendars.refetch.mock.calls.length, store.datesChanged]).toEqual([1, 1])
    show.value = true
    await nextTick()
    expect(field().value).toBe('')
  })

  it('keeps the window open on an address that was refused, with the reason under it', async () => {
    server.answer.mockRejectedValue({ messages: ['This address was not found.'] })
    await paste(ADDRESS)
    button('Add').click()
    await flush()
    const reason = root.querySelector('[role="alert"]')
    expect(reason?.textContent?.trim()).toBe('This address was not found.')
    expect(field().getAttribute('aria-describedby')).toBe(reason?.id)
    expect([show.value, field().value, server.toasts]).toEqual([true, ADDRESS, []])
    expect(store.calendars.refetch).not.toHaveBeenCalled()

    //// Another address: the reason of the first one is gone while it is read.
    server.answer.mockResolvedValue('external|a')
    button('Add').click()
    await nextTick()
    expect(root.querySelector('[role="alert"]')).toBeNull()
    expect(button('Add').getAttribute('aria-busy')).toBe('true')
    await flush()
    expect(show.value).toBe(false)
  })

  //// Pressed again while the calendar was read, which takes seconds, it was added twice (25.12.2026).
  it('takes Enter for the button, and sends once what is asked twice', async () => {
    const enter = () => field().dispatchEvent(new KeyboardEvent('keydown', { key: 'Enter' }))
    enter()
    expect(server.answer).not.toHaveBeenCalled()
    await paste(ADDRESS)
    enter()
    await nextTick()
    enter()
    button('Add').click()
    await flush()
    expect(server.answer).toHaveBeenCalledTimes(1)
  })
})
