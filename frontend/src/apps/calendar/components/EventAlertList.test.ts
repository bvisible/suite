//// Neoffice — added file (no upstream equivalent): the hour of an alert is on the reader's clock (24.12.2026).
import { afterEach, expect, it, vi } from 'vitest'
import { createApp, h } from 'vue'

import EventAlertList from '@/apps/calendar/components/EventAlertList.vue'
import dayjs from '@/apps/calendar/utils/dayjs'

import 'dayjs/esm/locale/fr'

vi.mock('@/apps/calendar/reminders', () => ({ requestAlertPermission: () => {} }))
vi.mock('frappe-ui', async () => {
  const { defineComponent, h } = await import('vue')
  return {
    Button: defineComponent({ setup: () => () => h('button') }),
    FormControl: defineComponent({
      props: { type: String, format: String },
      setup: (p) => () => h('i', { 'data-type': p.type, 'data-format': p.format }),
    }),
  }
})

afterEach(() => dayjs.locale('en'))

it('asks for the hour of an alert as the reader writes it', () => {
  const format = () => {
    const root = document.createElement('div')
    const alerts = [{ type: 'AbsoluteTrigger', date: '2026-12-24', time: '14:00' }]
    const app = createApp({ setup: () => () => h(EventAlertList, { alerts }) })
    app.config.globalProperties.__ = (text: string) => text
    app.mount(root)
    const asked = root.querySelector('[data-type="time"]')?.getAttribute('data-format')
    app.unmount()
    return asked
  }
  expect(format()).toBe('h:mm A')
  dayjs.locale('fr')
  expect(format()).toBe('HH:mm')
})
