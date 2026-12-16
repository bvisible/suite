//// Neoffice — added file (no upstream equivalent): Meet offers to create a meeting only to who may (a portal
//// account joins by code or link; the server refuses its creation).
import { afterEach, describe, expect, it, vi } from 'vitest'
import { createApp, defineComponent, h } from 'vue'

import Home from './Home.vue'

const state = vi.hoisted(() => ({
  meetings: true,
  commands: (): Array<{ id: string }> => [],
}))

vi.mock('@/platform/session', async (original) => ({
  ...(await original<typeof import('@/platform/session')>()),
  useSession: () => ({
    user: { value: null },
    capabilities: { value: { meetings: state.meetings } },
  }),
}))
vi.mock('vue-router', async (original) => ({
  ...(await original<typeof import('vue-router')>()),
  useRouter: () => ({ push: vi.fn() }),
}))
vi.mock('@/stores/root', () => ({
  useRootStore: () => ({
    registerPaletteGroups: (
      _key: string,
      groups: () => Array<{ commands: Array<{ id: string }> }>,
    ) => {
      state.commands = () => groups().flatMap((group) => group.commands)
      return () => {}
    },
  }),
}))
vi.mock('../composables/useStartMeeting', () => ({
  useStartMeeting: () => ({ isStartingMeeting: { value: false }, startMeeting: vi.fn() }),
}))
vi.mock('frappe-ui', () => {
  const box = defineComponent({
    setup:
      (_props, { slots }) =>
      () =>
        h('div', slots.default?.()),
  })
  const button = defineComponent({
    setup:
      (_props, { slots }) =>
      () =>
        h('button', slots.default?.()),
  })
  const empty = defineComponent({ setup: () => () => null })
  return {
    Button: button,
    Dialog: empty,
    PageHeader: box,
    PageHeaderTitle: empty,
    TextInput: empty,
  }
})
vi.mock('../components/NewMeetDialog.vue', () => ({ default: { render: () => null } }))
vi.mock('../components/RecentRecordings.vue', () => ({ default: { render: () => null } }))
vi.mock('../components/RecentRooms.vue', () => ({ default: { render: () => null } }))
vi.mock('../components/ScheduleMeetingDialog.vue', () => ({ default: { render: () => null } }))
vi.mock('../components/UpcomingMeetings.vue', () => ({ default: { render: () => null } }))

let unmount: (() => void) | null = null
function open(): string[] {
  const root = document.createElement('div')
  document.body.append(root)
  const app = createApp(Home)
  app.mount(root)
  unmount = () => app.unmount()
  return [...root.querySelectorAll('.meeting-action')].map(
    (button) => button.textContent?.trim() ?? '',
  )
}

afterEach(() => {
  unmount?.()
  unmount = null
  document.body.innerHTML = ''
  state.meetings = true
})

describe('Meet home', () => {
  it('offers every meeting action to who may create a meeting', () => {
    expect(open()).toEqual(['Instant meet', 'New meet', 'Schedule meet', 'Join with code'])
    expect(state.commands().map((command) => command.id)).toEqual([
      'meet-start-open',
      'meet-new',
      'meet-join-code',
      'meet-schedule',
    ])
  })

  it('offers only to join to an account that may not create one', () => {
    state.meetings = false

    expect(open()).toEqual(['Join with code'])
    expect(state.commands().map((command) => command.id)).toEqual(['meet-join-code'])
  })
})
