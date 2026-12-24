import { computed } from 'vue'

import { api, useQuery } from '@/api'
import {
  eventSpan,
  formSpan,
  ownConflicts,
  type AvailabilityCalendar,
  type BusyCandidate,
  type FormTimes,
} from '@/apps/calendar/utils/availability'
import { utcDayEnd, utcDayStart } from '@/apps/calendar/utils/datetime'
//// Neoffice — clockTime: the reader's clock (maintenance#1321).
import { clockTime, isAllDayEvent } from '@/apps/calendar/utils/eventTime'
import { userTimeZone } from '@/platform/time-zone'

export interface AvailabilitySource {
  form: () => FormTimes
  account: () => string | undefined
  uid: () => string | undefined
  calendars: () => AvailabilityCalendar[] | undefined
  ownEmails: () => string[]
}

export function useAvailability(source: AvailabilitySource) {
  const span = computed(() => formSpan(source.form()))

  const ownWindow = computed(() => {
    const form = source.form()
    const account = source.account()
    if (!account || !span.value) return false
    return {
      account,
      from_date: utcDayStart(form.startDate),
      to_date: utcDayEnd(form.endDate),
      time_zone: userTimeZone(),
    }
  })
  const ownEvents = useQuery(api.calendar.events.window, () => ownWindow.value)

  const conflicts = computed(() => {
    const account = source.account()
    if (!account || !span.value || !ownEvents.data) return []
    return ownConflicts(ownEvents.data, span.value, {
      account,
      ownEmails: source.ownEmails(),
      calendars: source.calendars() ?? [],
      uid: source.uid(),
    })
  })

  return { conflicts }
}

export function conflictWhen(event: BusyCandidate) {
  if (isAllDayEvent({ ...event, show_without_time: !!event.show_without_time }))
    return __('all day')
  const span = eventSpan(event)
  const start = span.start.tz(userTimeZone())
  const end = span.end.tz(userTimeZone())
  //// Neoffice — clockTime: « Chevauche … 16:00 – 17:00 », upstream's « 4:00 PM » for an English reader only (24.12.2026).
  const when = (day: typeof start) =>
    start.isSame(end, 'day')
      ? clockTime(day, 'h:mm A')
      : clockTime(day, 'MMM D, h:mm A', 'D MMM, LT')
  return `${when(start)} – ${when(end)}`
}
