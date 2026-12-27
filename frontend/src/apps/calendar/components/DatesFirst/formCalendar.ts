import { computed, ref, watch } from 'vue'

import { userStore } from '@/apps/calendar/stores/user'
import { defaultCalendar, destinationOptions } from '@/apps/calendar/utils/calendars'
//// Neoffice — the words of the choice below are translated.
import { translate as __ } from '@/platform/translation'

export type FormCalendarOption = ReturnType<typeof userStore>['calendarOptions'][number]

/**
 * The calendar a new event or time off goes on: one of the account's calendars it may write to,
 * the account's default until the person picks another. Call it in a component's setup.
 * @param account the account the entry is made in
 * @param initial the picked calendar as `account|calendar id`, or '' for the default
 * @param elsewhere //// Neoffice — whether the entry may go in another account, below
 */
export function useFormCalendar(
  account: () => string | undefined,
  initial = '',
  //// Neoffice — a new event goes in any calendar the person may write in, a colleague's too: the account goes with the
  //// choice (`accountId`). Upstream offers those of the open account alone, which is still so for time off, one's own,
  //// and for an event that exists, which stays in its own.
  elsewhere: () => boolean = () => false,
) {
  const store = userStore()
  const calendar = ref(initial)
  const options = computed(() =>
    destinationOptions(store.calendarOptions, calendar.value)
      .filter((option) => option.account === account() || elsewhere())
      //// Neoffice — a calendar of somebody else's is named with its owner.
      .map((option) =>
        option.account === account() || !option.description
          ? option
          : { ...option, label: __('{0} · {1}', [option.label, option.description]) },
      ),
  )
  watch(
    //// Neoffice — `elsewhere`: a colleague's calendar was picked, then the entry became the person's own (time off).
    [() => store.calendars.data, elsewhere],
    ([calendars]) => {
      const fallback = defaultCalendar(calendars?.filter((row) => row.account === account()))
      if (!elsewhere() && calendar.value && !calendar.value.startsWith(`${account()}|`))
        calendar.value = ''
      if (!calendar.value && fallback) calendar.value = `${account()}|${fallback.id}`
    },
    { immediate: true },
  )
  const calendarId = computed(() => calendar.value.split('|')[1] ?? '')
  //// Neoffice — the account the entry is written in, which goes with the calendar.
  const accountId = computed(() => calendar.value.split('|')[0] || account() || '')
  const picked = computed(() => options.value.find((option) => option.value === calendar.value))
  return { calendar, options, calendarId, accountId, picked }
}
