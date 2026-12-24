//// Neoffice — added file (no upstream equivalent): tests of the card of a date of the ERP (maintenance#1428).
import { afterEach, describe, expect, it, vi } from 'vitest'
import { createApp } from 'vue'

import ErpDateDetail from '@/apps/calendar/components/ErpDateDetail.vue'

vi.mock('@/apps/calendar/utils/datetime', async (original) => ({
  ...(await original<object>()),
  fromEventZone: (value: string) => ({ value }),
}))
vi.mock('@/apps/calendar/utils/eventTime', async (original) => ({
  ...(await original<object>()),
  formatEventWhen: () => 'Monday 12 October',
}))

let app: ReturnType<typeof createApp> | undefined
afterEach(() => {
  app?.unmount()
  document.body.innerHTML = ''
})

const card = (more: { route: string; open_label?: string }) => {
  const element = document.createElement('div')
  document.body.append(element)
  app = createApp(ErpDateDetail, {
    calendarEvent: {
      title: 'Boiler check',
      start: '2026-10-12T14:30:00',
      duration: 'PT1H',
      time_zone: 'Europe/Zurich',
      calendars: [{ calendar_name: 'Activities' }],
      ...more,
    },
  })
  app.config.globalProperties.__ = (text: string) => text
  app.mount(element)
  return { link: element.querySelector('a'), text: element.textContent ?? '' }
}

describe('the way out of the card of a date of the ERP', () => {
  it('opens the document, where the date is changed', () => {
    const { link, text } = card({ route: '/app/todo/TODO-1' })
    expect(link?.getAttribute('href')).toBe('/app/todo/TODO-1')
    expect(link?.textContent?.trim()).toBe('Open the document')
    expect(text).toContain('open the document to change it')
  })

  it('says what it opens when that is not the document', () => {
    const { link, text } = card({
      route: '/app/dispatch/garage?day=2026-10-12',
      open_label: 'See it on the planning',
    })
    expect(link?.getAttribute('href')).toBe('/app/dispatch/garage?day=2026-10-12')
    expect(link?.textContent?.trim()).toBe('See it on the planning')
    expect(text).not.toContain('open the document')
  })
})
