//// Neoffice — added file (no upstream equivalent): what the page asks before a calendar goes. One of the person's own is
//// deleted with its events; one from Google, Outlook or Apple only stops being shown.
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { createApp, defineComponent, h, nextTick, ref } from 'vue'

import type { CalendarRow } from '@/apps/calendar/utils/calendars'

import DeleteCalendarModal from './DeleteCalendarModal.vue'

interface Asked {
  title: string
  message: string
  actions: { label: string; onClick: () => Promise<void> }[]
}

const state = vi.hoisted(() => ({
  asked: new Array<Asked>(),
  removed: vi.fn(async (_input: unknown) => undefined),
  toasts: new Array<string>(),
}))
vi.mock('@/api', () => ({
  api: { calendar: { calendars: { delete: 'delete' } } },
  useMutation: () => ({ isPending: false, run: state.removed }),
}))
vi.mock('@/apps/calendar/utils', () => ({
  raiseToast: (message: string) => state.toasts.push(message),
}))
vi.mock('@/platform/feedback/AdaptiveDialog.vue', () => ({
  default: defineComponent({
    props: ['open', 'title', 'message', 'actions'],
    setup: (props) => () => {
      state.asked = [{ title: props.title, message: props.message, actions: props.actions }]
      return h('dialog')
    },
  }),
}))

const PERSONAL: CalendarRow = {
  name: 'mine|a',
  account: 'mine',
  id: 'a',
  _name: 'Personal',
  default: 0,
  visible: 1,
  may_write_all: 1,
  may_delete: 1,
}
const show = ref(true)
let app: ReturnType<typeof createApp>
async function open(calendar: CalendarRow) {
  show.value = true
  app = createApp({
    setup: () => () =>
      h(DeleteCalendarModal, {
        modelValue: show.value,
        calendar,
        'onUpdate:modelValue': (value?: boolean) => (show.value = !!value),
      }),
  })
  app.mount(document.createElement('div'))
  await nextTick()
}

beforeEach(() => {
  window.__ = (text: string, values?: unknown) =>
    text.replace(/\{(\d+)\}/g, (_, index) => String([values].flat()[Number(index)]))
})
afterEach(() => {
  app.unmount()
  state.removed.mockClear()
  state.toasts.length = 0
})

it.each([
  [
    PERSONAL,
    ['Delete Personal?', "can't be undone", 'Delete', 'Calendar deleted'],
    { account: 'mine', id: 'a' },
  ],
  [
    {
      ...PERSONAL,
      account: 'external',
      id: 'g',
      _name: 'Gmail',
      outside: { service: 'Google', read_at: null, trouble: '' },
    },
    ['Remove Gmail?', 'Nothing changes where it comes from', 'Remove', 'Calendar removed'],
    { account: 'external', id: 'g' },
  ],
])(
  'asks before a calendar goes, in the words of what happens to it',
  async (calendar, said, sent) => {
    const [title, message, action, done] = said
    await open(calendar)
    const [asked] = state.asked
    expect(asked.title).toBe(title)
    expect(asked.message).toContain(message)
    expect(asked.actions.map(({ label }) => label)).toEqual([action])
    await asked.actions[0].onClick()
    expect(state.removed.mock.calls).toEqual([[sent]])
    expect(state.toasts).toEqual([done])
    expect(show.value).toBe(false)
  },
)

//// The people it is shared with lose it too: it is said before, with their name when there is one.
it.each([
  [[], 'Every event'],
  [[{ _name: 'Paul Exemple' }], 'Shared with Paul Exemple. Every event'],
  [[{ _name: '' }], 'Shared with 1 person. Every event'],
  [[{ _name: 'Paul Exemple' }, { _name: 'Luc Exemple' }], 'Shared with 2 people. Every event'],
])('says who else has the calendar before it goes', async (people, said) => {
  const share_with = people.map((person, index) => ({
    ...person,
    principal_id: `p${index}`,
    may_write_all: 0 as const,
  }))
  await open({ ...PERSONAL, share_with })
  expect(state.asked[0].message.startsWith(said)).toBe(true)
})
