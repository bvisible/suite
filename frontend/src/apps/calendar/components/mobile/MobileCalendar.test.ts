import { afterEach, describe, expect, it, vi } from 'vitest'
import { createApp, h, nextTick } from 'vue'

import MobileCalendar from '@/apps/calendar/components/mobile/MobileCalendar.vue'
import dayjs from '@/apps/calendar/utils/dayjs'

import 'dayjs/esm/locale/fr' //// Neoffice — for the clock of the list, below.

vi.mock('@/platform/idle', () => ({ whenIdle: (run: () => void) => run() }))
const sheets = vi.hoisted((): string[] => [])
vi.mock('@/platform/area-sidebar', () => ({
  openAreaSidebar: (area: string) => sheets.push(area),
}))

const translate = (text: string) => text
vi.stubGlobal('__', translate)

let cleanup: (() => void) | undefined
afterEach(() => {
  cleanup?.()
  vi.useRealTimers()
})

function mount(selectDate: (date: string) => void) {
  const root = document.createElement('div')
  document.body.appendChild(root)
  const app = createApp({
    setup: () => () =>
      h(MobileCalendar, {
        events: [],
        selected: '2026-11-15',
        view: 'month',
        now: new Date('2026-11-15'),
        calendarColor: () => 'blue',
        onSelectDate: selectDate,
      }),
  })
  app.config.globalProperties.__ = translate
  app.mount(root)
  cleanup = () => {
    app.unmount()
    root.remove()
  }
  const box = root.querySelector<HTMLElement>('.phone-calendar')!
  Object.defineProperty(box, 'clientWidth', { value: 400 })
  const touch = (type: string, x: number) =>
    box.dispatchEvent(
      Object.assign(new Event(type, { cancelable: true }), {
        [type === 'touchend' ? 'changedTouches' : 'touches']: [{ screenX: x, screenY: 300 }],
        touches: type === 'touchend' ? [] : [{ screenX: x, screenY: 300 }],
      }),
    )
  return { root, touch }
}

const header = (root: Element) =>
  root.querySelector('button[aria-label$="pick a date"]')!.textContent

describe('the calendar on a phone', () => {
  it('opens the views and calendars from the ☰ before the title', async () => {
    const { root } = mount(() => {})
    await nextTick()
    root.querySelector<HTMLElement>('button[aria-label="Menu"]')!.click()
    expect(sheets).toEqual(['calendar'])
  })
})

describe('swiping the month on a phone', () => {
  it('names the month a release would land on once the drag has gone far enough', async () => {
    vi.useFakeTimers()
    const picked: string[] = []
    const { root, touch } = mount((date) => picked.push(date))
    await nextTick()
    expect(header(root)).toContain('November')

    touch('touchstart', 300)
    touch('touchmove', 250)
    await nextTick()
    expect(header(root)).toContain('November')

    touch('touchmove', 100)
    await nextTick()
    expect(header(root)).toContain('December')

    touch('touchmove', 260)
    await nextTick()
    expect(header(root)).toContain('November')

    touch('touchmove', 100)
    touch('touchend', 100)
    await vi.runAllTimersAsync()
    expect(picked).toEqual(['2026-12-15'])
  })
})

//// Neoffice — the week gave its hours on the reader's clock, the phone still wrote « 9 – 10 am » (24.12.2026).
describe('the hours on a phone', () => {
  it('are on the reader’s clock, as those of the week', () => {
    const clock = () =>
      mount(() => {})
        .root.querySelector('[data-clock]')
        ?.getAttribute('data-clock')
    expect(clock()).toBe('12h')
    cleanup?.()
    dayjs.locale('fr')
    expect(clock()).toBe('24h')
    dayjs.locale('en')
  })
})
