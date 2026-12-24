//// Neoffice — added file (no upstream equivalent): whose a calendar is, who sees it and what the reader may do with it, in
//// the same words in the menu and in the settings.
import { userStore } from '@/apps/calendar/stores/user'
import type { CalendarRow } from '@/apps/calendar/utils/calendars'
import { outsideStanding } from '@/apps/calendar/utils/outsideCalendars'
import { translate as __ } from '@/platform/translation'

export const useStanding = () => {
  const store = userStore()

  /** Whose calendar it is, '' for one's own and for one from outside. The server says it for a calendar kept in Neoffice
   *  (suite/calendar/shares.py); a mail account says its own name. */
  const ownerName = (calendar: CalendarRow): string => {
    if (calendar.account === store.accountId) return ''
    if (calendar.owner_name) return calendar.owner_name
    const accounts = store.userResource.data?.all_accounts ?? []
    return accounts.find((account) => account.id === calendar.account)?._name ?? ''
  }

  const standing = (calendar: CalendarRow): string => {
    if (calendar.outside) return outsideStanding(calendar.outside)
    const owner = ownerName(calendar)
    if (!calendar.may_write_all) return owner ? __('From {0}, to read', [owner]) : __('To read')
    //// The calendar's own « From »: for the other applications of the site it is a date's (« À partir du »).
    if (owner) return __('From {0}', [owner], 'Calendars')
    const people = calendar.share_with ?? []
    if (!people.length) return __('Only you')
    const [person] = people
    if (people.length > 1) return __('Shared with {0} people', [people.length])
    //// The mail server names nobody in this list, a calendar kept in Neoffice does.
    if (!person._name) return __('Shared with 1 person')
    return person.may_write_all
      ? __('{0} modifies it', [person._name])
      : __('{0} sees it', [person._name])
  }

  return { ownerName, standing }
}
