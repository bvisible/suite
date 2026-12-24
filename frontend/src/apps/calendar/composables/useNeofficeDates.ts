//// Neoffice — added file (no upstream equivalent): the dates of Neoffice (tasks, leaves, bookings...), the read-only lists
//// the server adds to a person's calendars (suite/calendar/sources.py), as the menu and the settings read them. A list
//// is switched like any calendar (useCalendarActions); whose dates they show is one choice for all of them.
import { frappeRequest } from 'frappe-ui'
import { computed } from 'vue'

import { userStore } from '@/apps/calendar/stores/user'
import { raiseToast } from '@/apps/calendar/utils'
import type { CalendarRow } from '@/apps/calendar/utils/calendars'
import { isErpCalendar, listedDates } from '@/apps/calendar/utils/erpDates'
import { translate as __ } from '@/platform/translation'

export type DatesScope = 'mine' | 'all'

export const useNeofficeDates = () => {
  const store = userStore()

  const lists = computed<CalendarRow[]>(() => (store.calendars.data ?? []).filter(isErpCalendar))
  const listed = computed(() => listedDates(lists.value))
  const count = computed(() =>
    __('{0} of {1}', [listed.value.filter((list) => list.visible).length, listed.value.length]),
  )

  const scope = computed<DatesScope>(() => (lists.value[0]?.scope === 'all' ? 'all' : 'mine'))
  const canChooseScope = computed(() => lists.value.some((list) => list.scoped))
  const setScope = async (chosen: DatesScope) => {
    if (chosen === scope.value) return
    try {
      await frappeRequest({
        url: 'suite.calendar.sources.set_calendar_scope',
        params: { account: store.accountId, scope: chosen },
      })
      await store.calendars.refetch()
      store.datesChanged += 1
    } catch {
      raiseToast(__('Could not change whose dates are shown.'), 'error')
    }
  }

  return { lists, listed, count, scope, canChooseScope, setScope }
}
