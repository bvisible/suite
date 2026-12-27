import { defineComponent, h } from 'vue'

export * from '../../../node_modules/frappe-ui/experimental/CommandPalette'
export { colorMap as CalendarColorMap } from '../../../node_modules/frappe-ui/experimental/Calendar/calendarUtils'

export const Calendar = defineComponent({
  //// Neoffice — it says the clock the page asked for (MobileCalendar.test.ts), upstream's draws an empty box.
  setup: (_, { attrs, expose }) => {
    expose({ setCalendarDate: () => {} })
    return () => h('div', { 'data-clock': Object(attrs.config).timeFormat })
  },
})
export const calendarDaySpan = () => undefined
export const Icon = defineComponent({
  inheritAttrs: false,
  props: { name: String },
  setup:
    (_props, { attrs }) =>
    () =>
      h('span', attrs),
})
