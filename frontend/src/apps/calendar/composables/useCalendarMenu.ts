//// Neoffice — added file (no upstream equivalent): the calendars as the Neoffice menu lists them (neoffice/cockpit.ts),
//// and as the page's own sidebar and the phone's sheet do where the menu is not drawn (AppSidebar.vue).
////
//// One list for all the person's calendars, their own, those shared with them and those from outside: a mark at the right
//// of the row says which, an eye when it is only read, people when it is shared. One gear at the head of the list, for the
//// settings of them all; a click on a row shows or hides it. Then the dates of Neoffice (tasks, leaves, bookings...,
//// maintenance#1428): a list of its own, which folds and says how many are shown.
////
//// Between the two, the pages others book an hour on (upstream's BookingPagesSection.vue, which only its own sidebar
//// draws): beside the Neoffice menu a page was made, by the palette, then found nowhere, its link open to all.
import { computed, type Ref } from 'vue'

import { openBookingList } from '@/apps/calendar/composables/bookingList'
import { openBookingPageForm } from '@/apps/calendar/composables/bookingPageForm'
import { useBookingPages } from '@/apps/calendar/composables/bookingPages'
import { useCalendarActions } from '@/apps/calendar/composables/useCalendarActions'
import { useNeofficeDates } from '@/apps/calendar/composables/useNeofficeDates'
import { useStanding } from '@/apps/calendar/composables/useStanding'
import { userStore } from '@/apps/calendar/stores/user'
import { calendarsByOwner, type CalendarRow } from '@/apps/calendar/utils/calendars'
import { isErpCalendar } from '@/apps/calendar/utils/erpDates'
import { isLate } from '@/apps/calendar/utils/outsideCalendars'
import type { CockpitNavItem, CockpitNavSection } from '@/neoffice/cockpit'
import { openSettings } from '@/platform/settings'
import { translate as __ } from '@/platform/translation'

export const DATES = 'erp'
const BOOKING_PAGES = 'booking-pages'

export interface CalendarGroup {
  key: string
  label: string
  count: string
  calendars: CalendarRow[]
}

/** How the page names a calendar, and the colour it draws it in. */
interface CalendarLook {
  label: (calendar: CalendarRow) => string
  color: (calendar: CalendarRow) => string
}

export const useCalendarMenu = (
  look: CalendarLook,
  folded: Ref<string[]>,
  isPhone: () => boolean = () => false,
) => {
  const store = userStore()
  const { ownerName, standing } = useStanding()
  const actions = useCalendarActions()
  const dates = useNeofficeDates()
  const bookings = useBookingPages()

  const groups = computed<CalendarGroup[]>(() => {
    const { own, shared, frappe } = calendarsByOwner(
      (store.calendars.data ?? []).filter((calendar) => !isErpCalendar(calendar)),
      store.accountId,
    )
    const mine = {
      key: 'mine',
      label: __('My calendars'),
      count: '',
      calendars: [...own, ...shared, ...frappe],
    }
    if (!dates.listed.value.length) return [mine]
    return [
      mine,
      {
        key: DATES,
        label: __('Dates of Neoffice'),
        count: dates.count.value,
        calendars: dates.listed.value,
      },
    ]
  })

  const isFolded = (key: string) => folded.value.includes(key)
  const fold = (key: string, away: boolean) => {
    folded.value = [...folded.value.filter((kept) => kept !== key), ...(away ? [key] : [])]
  }

  const openCalendarSettings = () => openSettings('calendar.calendars')

  /** Whose dates they are, the last line of their list: a click shows the other choice. */
  const scope = computed(() => {
    if (!dates.canChooseScope.value) return null
    const everyone = dates.scope.value === 'all'
    return {
      label: everyone ? __('Everyone’s dates') : __('My dates'),
      icon: everyone ? 'lucide-users' : 'lucide-user-check',
      onClick: () => void dates.setScope(everyone ? 'mine' : 'all'),
    }
  })

  const mark = (calendar: CalendarRow): Partial<CockpitNavItem> => {
    if (isErpCalendar(calendar)) return {}
    if (!calendar.may_write_all) {
      const { outside } = calendar
      if (!outside) return { readOnly: true, readOnlyTitle: standing(calendar) }
      //// The list says no hour, it may be open since this morning: the settings do. One that is not read any more warns
      //// here, for what it shows may be old.
      const told = { readOnly: true, readOnlyTitle: outside.trouble || __('To read') }
      return isLate(outside) ? { ...told, badge: '!' } : told
    }
    const shared = !!ownerName(calendar) || !!calendar.share_with?.length
    return shared ? { shared, sharedTitle: standing(calendar) } : {}
  }

  const row = (calendar: CalendarRow): CockpitNavItem => ({
    label: look.label(calendar),
    color: look.color(calendar),
    dim: !calendar.visible,
    ...mark(calendar),
    onClick: () => void actions.toggleVisible(calendar),
  })

  /** A click shows a page's bookings, its gear the page itself. A phone has them in the sheet of the calendars, and
   *  none of these windows. A page takes its bookings in a mailbox: without one, no other page is offered. */
  const bookingPages = computed<CockpitNavSection[]>(() => {
    const made = bookings.pages.data
    if (isPhone() || !made || !(made.length || store.hasMailbox)) return []
    const items = made.map((page): CockpitNavItem => ({
      label: page.title,
      icon: 'lucide-clock',
      badge: bookings.isOn(page) ? undefined : __('Off'),
      onClick: () => openBookingList(page),
      onGear: () => openBookingPageForm(page),
    }))
    if (store.hasMailbox)
      items.push({
        label: __('New booking page'),
        icon: 'lucide-plus',
        onClick: () => openBookingPageForm(),
      })
    return [
      {
        label: __('Booking pages'),
        collapsed: isFolded(BOOKING_PAGES),
        onToggle: () => fold(BOOKING_PAGES, !isFolded(BOOKING_PAGES)),
        items,
      },
    ]
  })

  const nav = computed<CockpitNavSection[]>(() => {
    const [mine, ...rest] = groups.value.map(({ key, label, count, calendars }) => {
      const items = calendars.map(row)
      if (key !== DATES)
        return {
          label,
          items,
          onGear: openCalendarSettings,
          gearTitle: __('Calendar settings'),
        }
      return {
        label,
        count,
        collapsed: isFolded(key),
        onToggle: () => fold(key, !isFolded(key)),
        items: scope.value ? [...items, scope.value] : items,
      }
    })
    return [mine, ...bookingPages.value, ...rest]
  })

  return { groups, scope, isFolded, fold, openCalendarSettings, nav }
}
