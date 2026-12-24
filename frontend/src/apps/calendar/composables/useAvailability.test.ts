//// Neoffice — added file (no upstream equivalent): the hours of « Overlaps … » are on the reader's clock (24.12.2026).
import { fromPartial } from '@total-typescript/shoehorn'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { conflictWhen } from '@/apps/calendar/composables/useAvailability'
import dayjs from '@/apps/calendar/utils/dayjs'

import 'dayjs/esm/locale/fr'

vi.mock('@/platform/time-zone', () => ({ userTimeZone: () => 'Europe/Zurich' }))

const at = (start: string, duration: string) =>
  conflictWhen(fromPartial({ start, duration, time_zone: 'Europe/Zurich', calendars: [] }))

afterEach(() => dayjs.locale('en'))

describe('when a conflict is', () => {
  it('keeps the 12-hour clock of an English reader', () => {
    expect(at('2026-12-24T16:00:00', 'PT1H')).toBe('4:00 PM – 5:00 PM')
    expect(at('2026-12-24T23:00:00', 'PT2H')).toBe('Dec 24, 11:00 PM – Dec 25, 1:00 AM')
  })

  it('is on the 24-hour clock of a French one', () => {
    dayjs.locale('fr')
    expect(at('2026-12-24T16:00:00', 'PT1H')).toBe('16:00 – 17:00')
    expect(at('2026-12-24T23:00:00', 'PT2H')).toBe('24 déc., 23:00 – 25 déc., 01:00')
  })
})
