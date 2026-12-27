import { userStore } from '@/apps/calendar/stores/user'
//// Neoffice — see below.
import { isKeptInNeoffice } from '@/apps/calendar/utils/calendars'
import { organisedElsewhere } from '@/apps/calendar/utils/guestCopy'

/**
 * Whether someone else organises an event, judged as the server judges it: by the reader's
 * participant identities, not every address their account may send mail as.
 *
 * @returns A check to call with the event, inside a computed where it should follow loading.
 */
export function useGuestCopy() {
  const store = userStore()
  return (event: { organizer?: string | null; account?: string }) =>
    //// Neoffice — an event of a calendar kept in Neoffice is nobody's copy: its owner changes the one a colleague wrote
    //// there. The server says the same (guest_copy.py).
    !isKeptInNeoffice(event.account ?? store.accountId) &&
    organisedElsewhere(event, {
      account: store.accountId,
      emails: (store.participantIdentities.data ?? []).map((identity) => identity.email),
    })
}
