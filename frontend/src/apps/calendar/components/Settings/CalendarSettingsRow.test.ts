//// Neoffice — added file (no upstream equivalent): « Share » is a button of the row, and on a phone a line of its menu.
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { createApp, defineComponent, h, ref } from 'vue'

import { useCalendarActions } from '@/apps/calendar/composables/useCalendarActions'
import type { CalendarRow } from '@/apps/calendar/utils/calendars'

import CalendarSettingsRow from './CalendarSettingsRow.vue'

interface Option {
  label: string
  condition?: () => boolean
}

const screen = vi.hoisted(() => ({ phone: false }))
vi.mock('@/platform/phone-width', () => ({
  useScreenSize: () => ({ isMobile: ref(screen.phone) }),
}))
vi.mock('@/api', () => ({ api: {}, client: {} }))
vi.mock('@/apps/calendar/stores/user', () => ({ userStore: () => ({ accountId: 'mine' }) }))
vi.mock('@/apps/calendar/utils/color', () => ({ eventColor: () => 'green' }))
vi.mock('@/platform/settings/SettingsListRow.vue', () => ({
  default: defineComponent(
    (props: { options: Option[]; title: string; openable: boolean }, { slots }) =>
      () => [
        slots.default?.(),
        slots.action?.(),
        ...props.options
          .filter((option) => option.condition?.() ?? true)
          .map((option) => h('li', option.label)),
      ],
    { props: ['options', 'title', 'openable'] },
  ),
}))
vi.mock('frappe-ui', () => ({
  Badge: { render: () => null },
  Button: { props: ['label'], render: (row: { label: string }) => h('button', row.label) },
}))

const work: CalendarRow = {
  name: 'mine|a',
  account: 'mine',
  id: 'a',
  _name: 'Work',
  default: 1,
  visible: 1,
  may_write_all: 1,
  may_delete: 1,
}

let app: ReturnType<typeof createApp>
function drawn(phone: boolean) {
  screen.phone = phone
  const root = document.createElement('div')
  app = createApp(CalendarSettingsRow, { calendar: work, actions: useCalendarActions() })
  app.mount(root)
  const texts = (tag: string) => [...root.querySelectorAll(tag)].map((each) => each.textContent)
  return { buttons: texts('button'), menu: texts('li') }
}

beforeEach(() => {
  window.__ = (text: string) => text
})
afterEach(() => app.unmount())

it('shares a calendar from a button of its row', () => {
  expect(drawn(false)).toEqual({ buttons: ['Share'], menu: ['Edit', 'Hide'] })
})

it('shares it from the row’s menu on a phone, where the row has no button', () => {
  const { buttons, menu } = drawn(true)
  expect(buttons).toEqual([])
  expect(menu).toContain('Share')
})
