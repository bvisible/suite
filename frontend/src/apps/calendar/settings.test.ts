//// Neoffice — added file (no upstream equivalent): who is offered which settings of the calendars.
import { expect, it, vi } from 'vitest'
import { ref } from 'vue'

import { calendarSettings } from '@/apps/calendar/settings'

const capabilities = ref({ jmap: false, calendar: false })
vi.mock('@/platform/session', () => ({ useSession: () => ({ capabilities }) }))

function offered(jmap: boolean, calendar: boolean) {
  capabilities.value = { jmap, calendar }
  if (!calendarSettings.condition()) return []
  return calendarSettings.tabs.flatMap((tab) =>
    !('condition' in tab) || tab.condition() ? [tab.id] : [],
  )
}

it('offers the calendars, those from outside and the dates of Neoffice without a mailbox of the mail server', () => {
  expect(offered(false, true)).toEqual(['calendar.calendars', 'calendar.outside', 'calendar.dates'])
})

it('keeps what only the mail server does for whoever has a mailbox there', () => {
  expect(offered(true, true)).toEqual([
    'calendar.calendars',
    'calendar.outside',
    'calendar.dates',
    'calendar.invite-addresses',
    'calendar.advanced',
  ])
})

it('offers nothing to somebody without a calendar', () => {
  expect(offered(false, false)).toEqual([])
})
