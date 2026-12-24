//// Neoffice — added file (no upstream equivalent): sharing a calendar with colleagues. The server replaces the whole list
//// of who has it, so what these tests hold is that nobody is dropped or changed who was not touched.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createApp, defineComponent, h, nextTick, ref } from 'vue'

import type { CalendarRow } from '@/apps/calendar/utils/calendars'
import { requireTestElement } from '@/platform/testing/dom'

import ShareCalendarModal from './ShareCalendarModal.vue'

const METHOD = 'suite.calendar.doctype.calendar.calendar.'
const server = vi.hoisted(() => ({
  answers: new Map<string, unknown>(),
  sent: new Array<{ url: string; params: unknown }>(),
  toasts: new Array<string>(),
  refetched: vi.fn(),
}))

vi.mock('@/apps/calendar/stores/user', () => ({
  userStore: () => ({ calendars: { refetch: server.refetched } }),
}))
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
          //// SAFETY: the actions of ShareCalendarModal, the one component mounted here.
          (
            props.actions as {
              label: string
              disabled?: boolean
              onClick: (context: { close: () => void }) => void
            }[]
          ).map((action) =>
            h(
              'button',
              { disabled: action.disabled, onClick: () => action.onClick({ close }) },
              action.label,
            ),
          ),
        ])
    },
  }),
}))
vi.mock('frappe-ui', () => ({
  frappeRequest: async ({ url, params }: { url: string; params: unknown }) => {
    server.sent.push({ url, params })
    const answer = server.answers.get(url)
    if (answer instanceof Error) throw answer
    return answer
  },
  Avatar: { render: () => null },
  Button: defineComponent({
    props: { label: { type: String, default: '' } },
    setup: (props) => () => h('button', { 'aria-label': props.label }),
  }),
  Combobox: defineComponent({
    props: { options: { type: Array<{ label: string; value: string }>, default: () => [] } },
    emits: ['update:modelValue'],
    setup: (props, { emit }) => {
      return () =>
        h(
          'menu',
          props.options.map((option) =>
            h('li', { onClick: () => emit('update:modelValue', option.value) }, option.label),
          ),
        )
    },
  }),
}))

const BOARD: CalendarRow = {
  name: 'me|b',
  account: 'me',
  id: 'b',
  _name: 'Board',
  color: '#30a66d',
  default: 0,
  visible: 1,
  may_write_all: 1,
  may_delete: 1,
}
const PEOPLE = [
  { id: 'ann', name: 'Ann', email: 'ann@example.com' },
  { id: 'bob', name: 'Bob', email: 'bob@example.com' },
]
const BOB = { principal_id: 'bob', may_read_free_busy: 1, may_read_items: 1, may_write_all: 0 }
//// Somebody who sees when the owner is busy and nothing else, whom the list of colleagues does not hold.
const CARLA = {
  principal_id: 'carla',
  _name: 'Carla',
  may_read_free_busy: 1,
  may_read_items: 0,
  may_write_all: 0,
}

const flush = () => new Promise((done) => setTimeout(done))
const show = ref(false)
let app: ReturnType<typeof createApp>
let root: HTMLElement
async function open(shared: unknown[] = []) {
  server.answers.set(`${METHOD}get_calendar`, { share_with: shared })
  show.value = true
  await flush()
}
const dialog = () => requireTestElement(root.querySelector('dialog'), HTMLElement)
const buttonOf = (label: string) =>
  requireTestElement(
    [...root.querySelectorAll('button')].find(
      (button) => button.textContent?.trim() === label || button.ariaLabel === label,
    ),
    HTMLButtonElement,
  )
const people = () =>
  [...root.querySelectorAll('ul > li')].map((row) => {
    const pressed = row.querySelector('[aria-checked="true"]')
    return [row.querySelector('p')?.textContent, pressed?.textContent?.trim()]
  })
const offered = () => [...root.querySelectorAll('menu li')].map((line) => line.textContent)
async function press(element: HTMLElement) {
  element.click()
  await flush()
}
const pickLevel = (person: string, label: string) => {
  const row = [...root.querySelectorAll('ul > li')].find((li) => li.textContent?.includes(person))
  return press(
    requireTestElement(
      [...(row?.querySelectorAll('[role="radio"]') ?? [])].find(
        (button) => button.textContent?.trim() === label,
      ),
      HTMLElement,
    ),
  )
}
const shares = () =>
  server.sent.filter((call) => call.url === `${METHOD}share_calendar`).map((call) => call.params)

beforeEach(() => {
  window.__ = (text: string) => text
  server.answers.set(`${METHOD}get_shareable_principals`, PEOPLE)
  show.value = false
  root = document.createElement('div')
  app = createApp({
    setup: () => () =>
      h(ShareCalendarModal, {
        modelValue: show.value,
        calendar: BOARD,
        'onUpdate:modelValue': (value?: boolean) => (show.value = !!value),
      }),
  })
  app.mount(root)
})
afterEach(() => {
  app.unmount()
  server.answers.clear()
  server.sent.length = server.toasts.length = 0
  server.refetched.mockClear()
})

describe('sharing a calendar', () => {
  it('gives it to a colleague to see, then to modify, once the button is pressed', async () => {
    await open()
    expect(dialog().textContent).toContain('Board')
    expect(people()).toEqual([])
    expect(buttonOf('Share').disabled).toBe(true)

    await press(requireTestElement(root.querySelector('menu li'), HTMLElement))
    expect(people()).toEqual([['Ann', 'See']])
    expect(offered()).toEqual(['Bob'])
    await pickLevel('Ann', 'Modify')
    expect(people()).toEqual([['Ann', 'Modify']])
    expect(shares()).toEqual([])

    await press(buttonOf('Share'))
    expect(shares()).toEqual([
      {
        account: 'me',
        id: 'b',
        share_with: [
          {
            principal_id: 'ann',
            may_read_free_busy: true,
            may_read_items: true,
            may_write_all: true,
            may_rsvp: true,
          },
        ],
      },
    ])
    expect(show.value).toBe(false)
    //// The menu says who has a calendar: it reads the list again.
    expect(server.refetched).toHaveBeenCalledOnce()
  })

  it('shows who has it today, and keeps those it did not touch as they were', async () => {
    await open([BOB, CARLA])
    expect(people()).toEqual([
      ['Bob', 'See'],
      ['Carla', undefined],
    ])
    expect(dialog().textContent).toContain('Sees only when you are busy')
    expect(buttonOf('Save').disabled).toBe(true)

    await pickLevel('Bob', 'Modify')
    await press(buttonOf('Save'))
    expect(shares()).toMatchObject([
      { share_with: [{ principal_id: 'bob', may_write_all: true }, CARLA] },
    ])
  })

  it('takes it back from somebody, and from nobody when it is cancelled', async () => {
    await open([BOB, CARLA])
    await press(buttonOf('Remove Bob'))
    expect(people()).toEqual([['Carla', undefined]])
    expect(offered()).toEqual(['Ann', 'Bob'])
    await press(buttonOf('Cancel'))
    expect(show.value).toBe(false)
    expect(shares()).toEqual([])

    await open([BOB, CARLA])
    expect(people()).toHaveLength(2)
    await press(buttonOf('Remove Bob'))
    await press(buttonOf('Save'))
    expect(shares()).toEqual([{ account: 'me', id: 'b', share_with: [CARLA] }])
  })

  it('stays open and says why when the server refuses', async () => {
    await open()
    await press(requireTestElement(root.querySelector('menu li'), HTMLElement))
    server.answers.set(
      `${METHOD}share_calendar`,
      Object.assign(new Error('x'), { messages: ['Only its owner can share it.'] }),
    )
    await press(buttonOf('Share'))
    expect(server.toasts).toEqual(['Only its owner can share it.'])
    expect(show.value).toBe(true)
    expect(people()).toEqual([['Ann', 'See']])
  })

  it('offers nothing to press when it could not read who has it, so nobody is dropped', async () => {
    server.answers.set(`${METHOD}get_shareable_principals`, new Error('offline'))
    await open([BOB])
    expect(dialog().textContent).toContain('Could not update sharing.')
    expect(people()).toEqual([])
    expect(buttonOf('Share').disabled).toBe(true)
  })

  it('says so when there is nobody to share with', async () => {
    server.answers.set(`${METHOD}get_shareable_principals`, [])
    await open()
    expect(dialog().textContent).toContain(
      'No colleague is available to share with on this server yet.',
    )
  })
})
