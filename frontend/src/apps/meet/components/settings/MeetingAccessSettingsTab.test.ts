//// Neoffice — added file (no upstream equivalent): the encryption switch stays away from a call it would cut
import { createPinia } from 'pinia'
import { afterEach, expect, it, vi } from 'vitest'
import { createApp, nextTick } from 'vue'

import MeetingAccessSettingsTab from './MeetingAccessSettingsTab.vue'

vi.mock('frappe-ui', async () => {
  const { h } = await import('vue')
  return {
    SettingsRow: {
      props: ['title'],
      setup: (props: { title: string }) => () => h('div', { 'data-row': '' }, props.title),
    },
    Switch: { setup: () => () => null },
    debounce: (run: unknown) => run,
    toast: { error: vi.fn(), success: vi.fn() },
  }
})
vi.mock('@/api', () => ({
  api: { meet: { rooms: { get: {}, updateSettings: {} }, devices: { register: {} } } },
  client: { mutation: vi.fn() },
  useMutation: () => ({ run: vi.fn(), isPending: false }),
  useQuery: () => ({ data: { e2ee_enabled: false }, isFetching: false, refetch: vi.fn() }),
}))
vi.mock('@/components/settings/AppSettingsBody.vue', async () => {
  const { h } = await import('vue')
  return {
    default: {
      setup:
        (_: unknown, { slots }: { slots: { default?: () => unknown } }) =>
        () =>
          h('div', slots.default?.()),
    },
  }
})
vi.mock('@/components/settings/AppSettingsHeader.vue', () => ({
  default: { setup: () => () => null },
}))
vi.mock('@/platform/translation', () => ({ translate: (text: string) => text }))
vi.mock('@/platform/feedback', () => ({ confirm: vi.fn() }))

let app: ReturnType<typeof createApp> | null = null

afterEach(() => {
  app?.unmount()
  app = null
})

async function controls(props: { enableEncryptionForNextCall?: boolean }) {
  const host = document.createElement('div')
  app = createApp(MeetingAccessSettingsTab, { meetingId: 'room-1', ...props })
  app.use(createPinia())
  app.mount(host)
  await nextTick()
  return [...host.querySelectorAll('[data-row]')].map((element) => element.textContent)
}

it('offers no encryption in a call of our own server, which cannot carry it', async () => {
  expect(await controls({})).toEqual(['Allow guests', 'Require host approval', 'Host only chat'])
})

it('offers it where the next call can be encrypted', async () => {
  expect(await controls({ enableEncryptionForNextCall: true })).toContain('End-to-end encryption')
})
