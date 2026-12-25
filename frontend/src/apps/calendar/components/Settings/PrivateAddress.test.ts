//// Neoffice — added file (no upstream equivalent): the private address of one's calendars, in the settings.
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { createApp, defineComponent, h, nextTick, reactive } from 'vue'

import { requireTestElement } from '@/platform/testing/dom'

import PrivateAddress from './PrivateAddress.vue'

interface Answer {
  enabled: boolean
  url: string
}
const ADDRESS = 'https://example.test/calendar.ics?token=secret'
const server = vi.hoisted(() => {
  const asked: string[] = []
  return { enabled: false, asked }
})

vi.mock('@/apps/calendar/utils', () => ({ raiseToast: vi.fn() }))
vi.mock('frappe-ui', () => {
  const plain = (tag: string) =>
    defineComponent({
      props: { label: { type: String, default: '' }, text: { type: String, default: '' } },
      setup:
        (props, { slots }) =>
        () =>
          h(tag, { title: props.text || undefined }, [props.label, slots.default?.()]),
    })
  return {
    Button: plain('button'),
    Tooltip: plain('span'),
    TextInput: defineComponent({
      props: { modelValue: { type: String, default: '' } },
      setup: (props) => () => h('input', { value: props.modelValue }),
    }),
    createResource: (options: {
      url: string
      auto?: boolean
      onSuccess: (answer: Answer) => void
    }) => {
      const resource = reactive<{ data: Answer | null; loading: boolean; submit: () => void }>({
        data: null,
        loading: false,
        submit() {
          const verb = options.url.split('.').at(-1) ?? ''
          server.asked.push(verb)
          if (!verb.startsWith('get')) server.enabled = !verb.startsWith('disable')
          resource.data = { enabled: server.enabled, url: server.enabled ? ADDRESS : '' }
          options.onSuccess(resource.data)
        },
      })
      if (options.auto) resource.submit()
      return resource
    },
  }
})

const asWritten = (message: string) => message
let app: ReturnType<typeof createApp>
const root = document.createElement('div')
function mount() {
  app = createApp(PrivateAddress)
  app.config.globalProperties.__ = asWritten
  app.mount(root)
}
async function press(label: string) {
  const button = Array.from(root.querySelectorAll('button')).find(
    (one) => one.textContent === label,
  )
  requireTestElement(button, HTMLButtonElement).click()
  await nextTick()
}

beforeEach(() => {
  window.__ = asWritten
  server.enabled = false
  server.asked = []
})
afterEach(() => app.unmount())

it('has no address until the person makes one, then shows it', async () => {
  mount()
  expect(root.querySelector('input')).toBeNull()
  await press('Create a private address')
  expect(root.querySelector('input')?.value).toBe(ADDRESS)
  const places = [...root.querySelectorAll('li')].map((place) => place.textContent ?? '')
  expect(places.map((place) => place.split(/[,:] /)[0])).toEqual([
    'Google Calendar',
    'Outlook on the web',
    'Calendar on a Mac',
  ])
  await press('Stop sharing')
  expect(root.querySelector('input')).toBeNull()
})

it('replaces the address only once it was asked twice', async () => {
  server.enabled = true
  mount()
  await press('New address')
  expect(server.asked).toEqual(['get_calendar_feed'])
  await press('The current address stops working. Click again to confirm.')
  expect(server.asked).toEqual(['get_calendar_feed', 'regenerate_calendar_feed'])
})
