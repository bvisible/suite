//// Neoffice — added file (no upstream equivalent): sharing a calendar with colleagues. The server call replaces the
//// whole list of who has access, so what these tests hold is that a change never drops anyone else's.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createApp, h, nextTick, reactive } from 'vue'

import type { CalendarRow } from '@/apps/calendar/utils/calendars'
import { requireTestElement } from '@/platform/testing/dom'

import CalendarSharing from './CalendarSharing.vue'

const METHOD = 'suite.calendar.doctype.calendar.calendar.'

interface Resource {
  url: string
  data: unknown
  loading: boolean
  fetch: () => void
  submit: (params: unknown) => void
}

const server = vi.hoisted(() => {
  const answers = new Map<string, unknown>()
  const sent: Array<{ url: string; params: unknown }> = []
  const toasts: string[] = []
  const refetched = vi.fn()
  return { answers, sent, toasts, refetched }
})

vi.mock('@/apps/calendar/stores/user', () => ({
  userStore: () => ({ calendars: { refetch: server.refetched } }),
}))
vi.mock('@/apps/calendar/utils', () => ({
  raiseToast: (message: string) => server.toasts.push(message),
}))
vi.mock('frappe-ui', async () => {
  const { defineComponent, h, reactive } = await import('vue')
  return {
    createResource: (options: {
      url: string
      makeParams?: () => unknown
      onSuccess?: (data: unknown) => void
    }) => {
      const resource = reactive<Resource>({
        url: options.url,
        data: null,
        loading: false,
        fetch() {
          server.sent.push({ url: options.url, params: options.makeParams?.() })
          if (!server.answers.has(options.url)) return
          resource.data = server.answers.get(options.url)
          options.onSuccess?.(resource.data)
        },
        submit(params: unknown) {
          server.sent.push({ url: options.url, params })
          options.onSuccess?.(null)
        },
      })
      return resource
    },
    Avatar: defineComponent({ setup: () => () => null }),
    FormControl: defineComponent({
      props: {
        modelValue: { type: String, default: '' },
        options: { type: Array<{ label: string; value: string }>, default: () => [] },
        disabled: Boolean,
      },
      emits: ['update:modelValue'],
      setup(props, { emit }) {
        return () =>
          h(
            'select',
            {
              value: props.modelValue,
              disabled: props.disabled,
              onChange: (event: Event) =>
                emit(
                  'update:modelValue',
                  requireTestElement(event.target, HTMLSelectElement).value,
                ),
            },
            props.options.map((option) =>
              h(
                'option',
                { value: option.value, selected: option.value === props.modelValue },
                option.label,
              ),
            ),
          )
      },
    }),
  }
})

const AGENDA: CalendarRow = {
  name: 'me|b',
  account: 'me',
  id: 'b',
  _name: 'Agenda',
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
//// `group` has access and is not in the list of colleagues: a change must keep it.
const SHARED_NOW = {
  share_with: [
    { principal_id: 'bob', may_read_free_busy: 1, may_read_items: 1, may_write_all: 0 },
    { principal_id: 'group', may_read_free_busy: 1, may_read_items: 0, may_write_all: 0 },
  ],
}

let unmount: (() => void) | null = null
async function open() {
  const root = document.createElement('div')
  document.body.append(root)
  const app = createApp({ render: () => h(CalendarSharing, { calendar: reactive({ ...AGENDA }) }) })
  app.mount(root)
  unmount = () => app.unmount()
  await nextTick()
  return root
}
const selects = (root: HTMLElement) => [...root.querySelectorAll('select')]
async function choose(root: HTMLElement, row: number, level: string) {
  const select = selects(root)[row]!
  select.value = level
  select.dispatchEvent(new Event('change'))
  await nextTick()
}
const shares = () => server.sent.filter((call) => call.url === `${METHOD}share_calendar`)

beforeEach(() => {
  server.answers.set(`${METHOD}get_shareable_principals`, PEOPLE)
  server.answers.set(`${METHOD}get_calendar`, SHARED_NOW)
})
afterEach(() => {
  unmount?.()
  unmount = null
  server.answers.clear()
  server.sent = []
  server.toasts = []
  server.refetched.mockClear()
  document.body.innerHTML = ''
})

describe('CalendarSharing', () => {
  it('shows each colleague with the access they have today', async () => {
    const root = await open()

    expect(root.textContent).toContain('Ann')
    expect(selects(root).map((select) => select.value)).toEqual(['none', 'read'])
    expect(server.sent[0]?.params).toEqual({ account: 'me' })
    expect(server.sent[1]?.params).toEqual({ account: 'me', id: 'b' })
  })

  it('gives one colleague access and keeps everyone else as they were', async () => {
    const root = await open()

    await choose(root, 0, 'write')

    expect(shares()).toHaveLength(1)
    expect(shares()[0]?.params).toEqual({
      account: 'me',
      id: 'b',
      share_with: [
        { principal_id: 'bob', may_read_free_busy: 1, may_read_items: 1, may_write_all: 0 },
        { principal_id: 'group', may_read_free_busy: 1, may_read_items: 0, may_write_all: 0 },
        {
          principal_id: 'ann',
          may_read_free_busy: true,
          may_read_items: true,
          may_write_all: true,
          may_rsvp: true,
        },
      ],
    })
    expect(server.toasts).toEqual(['Sharing updated.'])
    // The sidebar marks a shared calendar: it reads the list again.
    expect(server.refetched).toHaveBeenCalledTimes(1)
  })

  it('takes one colleague’s access away', async () => {
    const root = await open()

    await choose(root, 1, 'none')

    expect(shares()[0]?.params).toMatchObject({
      share_with: [{ principal_id: 'group' }],
    })
  })

  it('offers no choice until it knows who has access, so nothing is overwritten blind', async () => {
    server.answers.delete(`${METHOD}get_calendar`)

    const root = await open()

    expect(selects(root)).toHaveLength(0)
    expect(root.textContent).toContain('Loading colleagues…')
  })

  it('says so when there is nobody to share with', async () => {
    server.answers.set(`${METHOD}get_shareable_principals`, [])

    const root = await open()

    expect(selects(root)).toHaveLength(0)
    expect(root.textContent).toContain(
      'No colleague is available to share with on this server yet.',
    )
  })
})
