//// Neoffice — added file (no upstream equivalent): the hour of an alert is on the reader's clock (24.12.2026).
import { afterEach, expect, it, vi } from 'vitest'
import { createApp, h, nextTick, ref } from 'vue'

import CustomAlertDialog from '@/apps/calendar/components/DatesFirst/CustomAlertDialog.vue'
import dayjs from '@/apps/calendar/utils/dayjs'

import 'dayjs/esm/locale/fr'

vi.mock('frappe-ui', async () => {
  const { defineComponent, h } = await import('vue')
  const box = defineComponent({
    setup:
      (_, { slots }) =>
      () =>
        h('div', slots.default?.()),
  })
  return {
    BottomSheet: box,
    Dialog: box,
    Button: defineComponent({ setup: () => () => h('button') }),
    TabButtons: defineComponent({ setup: () => () => h('div') }),
    FormControl: defineComponent({
      props: { type: String, format: String },
      setup: (p) => () => h('i', { 'data-type': p.type, 'data-format': p.format }),
    }),
  }
})

afterEach(() => dayjs.locale('en'))

it('asks for the hour of an alert as the reader writes it', async () => {
  const format = async () => {
    const root = document.createElement('div')
    const open = ref(false)
    const alert = { type: 'AbsoluteTrigger', date: '2026-12-24', time: '14:00', action: 'Display' }
    const app = createApp({
      setup: () => () => h(CustomAlertDialog, { open: open.value, alert, startDate: '2026-12-25' }),
    })
    app.mount(root)
    open.value = true
    await nextTick()
    await nextTick()
    const asked = root.querySelector('[data-type="time"]')?.getAttribute('data-format')
    app.unmount()
    return asked
  }
  expect(await format()).toBe('h:mm A')
  dayjs.locale('fr')
  expect(await format()).toBe('HH:mm')
})
