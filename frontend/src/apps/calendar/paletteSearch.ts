import { computed } from 'vue'

import { api, useQuery, type OutputOf } from '@/api'
//// Neoffice — the reader's clock, 24 hours in French (maintenance#1321); upstream writes `h:mm A`.
import { clockTime, eventStartLocal, isAllDayEvent } from '@/apps/calendar/utils/eventTime'
import { useDefaultMailAccount } from '@/apps/mail'
import type { PaletteSearch, PaletteSearchResult, PaletteSearchSource } from '@/platform/contracts'
import { userTimeZone } from '@/platform/time-zone'
import { translate as __ } from '@/platform/translation'

const RESULT_LIMIT = 5

type FoundEvent = OutputOf<typeof api.calendar.events.search>[number]

function formatWallClock(start: ReturnType<typeof eventStartLocal>, allDay: boolean): string {
  //// Neoffice — the hour on the reader's clock (maintenance#1321); upstream: `h:mm A` for everybody.
  const day = start.format('D MMM YYYY')
  return allDay ? day : `${day}, ${clockTime(start, 'h:mm A')}`
}

function eventResult(event: FoundEvent): PaletteSearchResult {
  const start = eventStartLocal(event)
  const account = event.account
  const id = event.master_id || event.id
  return {
    id: `${account}:${id}:${event.recurrence_id ?? ''}`,
    title: event.title || __('Untitled event'),
    icon: 'lucide-calendar text-ink-gray-7',
    location: formatWallClock(start, isAllDayEvent(event)),
    to: {
      path: `/calendar/account/${encodeURIComponent(account)}/${start.year()}/${start.month() + 1}/${start.date()}`,
      query: { event: id, recurrence: event.recurrence_id || undefined, account },
    },
  }
}

function useEventSearch(term: () => string | false): PaletteSearch {
  const account = useDefaultMailAccount(
    (candidate) => candidate.in_calendar,
    () => Boolean(term()),
  )
  const found = useQuery(api.calendar.events.search, () => {
    const text = term()
    const id = account()
    return text && id
      ? { account: id, text, limit: RESULT_LIMIT, time_zone: userTimeZone() }
      : false
  })
  const results = computed(() => (found.data ?? []).map(eventResult))
  return {
    get results() {
      return results.value
    },
    get isFetching() {
      return found.isFetching
    },
    cancel: () => found.cancel(),
  }
}

export const calendarPaletteSearch: PaletteSearchSource = {
  label: () => __('Calendar'),
  use: useEventSearch,
}
