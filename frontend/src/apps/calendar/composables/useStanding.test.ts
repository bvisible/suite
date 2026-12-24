//// Neoffice — added file (no upstream equivalent): the words that say whose a calendar is are the calendar's own.
import { afterEach, beforeEach, expect, it, vi } from 'vitest'

import settingsPage from '@/apps/calendar/components/Settings/CalendarsSettings.vue?raw'
import type { CalendarRow } from '@/apps/calendar/utils/calendars'
import { timeSince } from '@/apps/calendar/utils/outsideCalendars'
import { setCatalog } from '@/platform/translation/translate'

import { useStanding } from './useStanding'

vi.mock('@/apps/calendar/stores/user', () => ({
  userStore: () => ({ accountId: 'mine', userResource: { data: { all_accounts: [] } } }),
}))

//// A site has one catalogue for all its applications and the last one installed wins: there, « From {0} » is a date's,
//// « New » a webshop's (« Neuf ») and « just now » the desk's. Seen on 24.12.2026: « À partir du Marie Exemple ».
beforeEach(() =>
  setCatalog({
    'From {0}': 'À partir du {0}',
    'From {0}:Calendars': 'De {0}',
    'just now': 'juste maintenant',
    'just now:Calendars': 'à l’instant',
  }),
)
afterEach(() => setCatalog({}))

it('says whose calendar it is in words no other application can change', () => {
  //// SAFETY: whose a calendar is reads these three fields only.
  const sales = { account: 'marie', owner_name: 'Marie', may_write_all: 1 } as CalendarRow
  expect(useStanding().standing(sales)).toBe('De Marie')
  const now = Date.parse('2026-12-24T14:00:00Z')
  expect(timeSince('2026-12-24T13:59:30Z', now)).toBe('à l’instant')
  expect(settingsPage).toContain("isMobile ? __('New', null, 'Calendars')")
})
