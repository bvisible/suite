// //// Neoffice — added file (no upstream equivalent): frappe-ui's date picker, as the build serves it (neoffice-calendar-i18n.ts).
import fs from 'node:fs'
import path from 'node:path'
import dayjs from 'dayjs/esm'
import { afterEach, describe, expect, it } from 'vitest'
import { createApp, h, nextTick } from 'vue'

import { setDateLocale } from '@/boot/dateLocale'
import { setCatalog } from '@/platform/translation/translate'

import { DATE_PICKER_REWRITES, rewriteCalendarFile } from '../../neoffice-calendar-i18n'

const pickerDir = path.resolve(
  __dirname,
  '../../../node_modules/frappe-ui/src/components/DatePicker',
)

let cleanup: (() => void) | undefined
const startOn = (day?: string) => Object.assign(window, { first_day_of_the_week: day })

afterEach(() => {
  cleanup?.()
  startOn(undefined)
  document.documentElement.lang = ''
  setDateLocale('en')
  setCatalog({})
})

/** The picker opened on a date: its header and the letter above each day. */
async function open(date: string) {
  const { default: DateCalendar } =
    await import('../../../node_modules/frappe-ui/src/components/DatePicker/DateCalendar.vue')
  const root = document.createElement('div')
  document.body.appendChild(root)
  const app = createApp({ setup: () => () => h(DateCalendar, { modelValue: date }) })
  app.mount(root)
  cleanup = () => {
    app.unmount()
    root.remove()
  }
  await nextTick()
  const grid = root.querySelector('[role="grid"]')!
  const letters = [...grid.firstElementChild!.children].map((cell) => cell.textContent!.trim())
  const above = (day: string) => {
    const cell = grid.querySelector(`[data-value="${day}"]`)!
    return letters[[...cell.parentElement!.children].indexOf(cell)]
  }
  return { letters, above, text: root.textContent! }
}

describe('a date is under the letter of its weekday', () => {
  it('in French, where the week begins on Monday', async () => {
    document.documentElement.lang = 'fr'
    setDateLocale()
    startOn('Monday')
    setCatalog({ Today: "Aujourd'hui" })
    const picker = await open('2026-12-24')
    expect(picker.letters).toEqual(['L', 'M', 'M', 'J', 'V', 'S', 'D'])
    // 24 December 2026 is a Thursday, and the picker showed it under « W »
    expect(dayjs('2026-12-24').day()).toBe(4)
    expect(picker.above('2026-12-24')).toBe('J')
    expect(picker.above('2026-12-27')).toBe('D')
    expect(picker.text).toContain('déc. 2026')
    // said without the page's own application: a pop-up of the editor is one of its own, and Drive's test mounts one
    expect(picker.text).toContain("Aujourd'hui")
  })

  it('in English, where the site begins the week on Sunday', async () => {
    startOn('Sunday')
    const picker = await open('2026-12-24')
    expect(picker.letters).toEqual(['S', 'M', 'T', 'W', 'T', 'F', 'S'])
    expect(picker.above('2026-12-27')).toBe('S')
    expect(picker.above('2026-12-23')).toBe('W')
  })
})

it('finds every text it rewrites in the frappe-ui this build installs', () => {
  // A frappe-ui update that changes one of them must fail here, not bring back English or the wrong weekday.
  for (const file of Object.keys(DATE_PICKER_REWRITES)) {
    const code = fs.readFileSync(path.join(pickerDir, file), 'utf8')
    const rewritten = rewriteCalendarFile(file, code, DATE_PICKER_REWRITES)
    expect(rewritten.missing, file).toBeUndefined()
    expect(rewritten.code, file).not.toMatch(
      /:label="todayLabel"|WEEKDAYS\[date|startOf\('week'\)|weekStart: 'sunday'/,
    )
  }
})
