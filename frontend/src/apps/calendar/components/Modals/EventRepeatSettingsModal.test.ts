//// Neoffice — added file (no upstream equivalent): a repeat chosen by a French reader. Upstream took the day's code from
//// the letters of the page's language, « je » on a Thursday, which the server refuses: no weekly event in French (24.12.2026).
import { afterEach, describe, expect, it, vi } from 'vitest'
import { createApp, h, nextTick } from 'vue'

import EventRepeatSettingsModal from '@/apps/calendar/components/Modals/EventRepeatSettingsModal.vue'
import dayjs from '@/apps/calendar/utils/dayjs'
import type { RecurrenceRule } from '@/apps/calendar/utils/format'

import 'dayjs/esm/locale/fr'

vi.mock('frappe-ui', async () => {
  const { defineComponent, h } = await import('vue')
  const Dialog = defineComponent({
    setup:
      (_, { slots }) =>
      () =>
        h('div', [slots.default?.(), slots.actions?.()]),
  })
  return {
    BottomSheet: Dialog,
    Dialog,
    Button: defineComponent({ props: { label: String }, setup: (p) => () => h('button', p.label) }),
    FormControl: defineComponent({ setup: () => () => h('input') }),
    TabButtons: defineComponent({
      props: { options: Array<{ label: string; value: string }> },
      emits: ['update:modelValue'],
      setup:
        (props, { emit }) =>
        () =>
          props.options?.map((option) =>
            h('button', { onClick: () => emit('update:modelValue', option.value) }, option.label),
          ),
    }),
  }
})

const translate = (text: string) => text
vi.stubGlobal('__', translate)

let cleanup: (() => void) | undefined
afterEach(() => {
  cleanup?.()
  dayjs.locale('en')
})

const mount = (rRule: Partial<RecurrenceRule>) => {
  const root = document.createElement('div')
  const applied = vi.fn()
  const app = createApp({
    setup: () => () =>
      h(EventRepeatSettingsModal, {
        modelValue: true,
        startDate: '2026-12-24',
        rRule,
        onUpdateRecurrenceRule: applied,
      }),
  })
  app.config.globalProperties.__ = translate
  app.provide('$dayjs', dayjs)
  app.mount(root)
  cleanup = () => app.unmount()
  const button = (label: string) =>
    [...root.querySelectorAll('button')].find((b) => b.textContent?.trim() === label)!
  const press = async (label: string) => {
    button(label).click()
    await nextTick()
  }
  const labels = () => [...root.querySelectorAll('button')].map((b) => b.textContent?.trim() ?? '')
  return { applied, button, labels, press }
}

describe('a repeat chosen on a French page', () => {
  it('names the weekday by its code, and ticks it', async () => {
    dayjs.locale('fr')
    const { applied, button, press } = mount({})
    await press('Week')
    expect(button('Th').className).toContain('bg-surface-gray-10')
    await press('Apply')
    expect(applied).toHaveBeenCalledWith({
      frequency: 'weekly',
      interval: 1,
      byDay: [{ day: 'th' }],
    })
  })

  it('offers the days from Monday to Sunday, as the grid shows them', async () => {
    dayjs.locale('fr')
    const { labels, press } = mount({})
    await press('Week')
    const days = labels().filter((label) => /^[A-Z][a-z]$/.test(label))
    expect(days).toEqual(['Mo', 'Tu', 'We', 'Th', 'Fr', 'Sa', 'Su'])
  })

  it('names the weekday of a monthly repeat by its code', async () => {
    dayjs.locale('fr')
    const { applied, press } = mount({
      frequency: 'monthly',
      byDay: [{ day: 'th', nthOfPeriod: 4 }],
    })
    await press('Apply')
    expect(applied).toHaveBeenCalledWith({
      frequency: 'monthly',
      interval: 1,
      byDay: [{ day: 'th', nthOfPeriod: 4 }],
    })
  })
})
