//// Neoffice — added file (no upstream equivalent): what the settings ask the server about the calendars of Google, Outlook
//// and Apple (suite/calendar/outside.py). Their name, their colour, their switch and their removal go through the calls of
//// any calendar (useCalendarActions.ts).
import { frappeRequest } from 'frappe-ui'

import { userStore } from '@/apps/calendar/stores/user'
import type { CalendarRow } from '@/apps/calendar/utils/calendars'
import type { OutsideState } from '@/apps/calendar/utils/outsideCalendars'

const METHOD = 'suite.calendar.outside.'

const ask = (method: string, params: Record<string, string> = {}) =>
  frappeRequest({ url: `${METHOD}${method}`, params })

/** The server's own sentence: why an address was refused, never the address. */
export const reasonOf = (error: unknown, otherwise: string): string =>
  //// SAFETY: read with ?. only; frappe-ui puts the server's own words in `messages`.
  (error as { messages?: string[] } | undefined)?.messages?.[0] || otherwise

export const useOutsideCalendars = () => {
  const store = userStore()

  //// The list says when each was read, the grid shows what is on them.
  const show = async () => {
    await store.calendars.refetch()
    store.datesChanged += 1
  }

  /** What can be added here: nothing on a site where no application reads such calendars. */
  const services = async (): Promise<string[]> => {
    const offered: unknown = await ask('get_services')
    return Array.isArray(offered) ? offered.map(String) : []
  }

  const follow = async (service: string, address: string) => {
    await ask('follow_calendar', { account: store.accountId, service, address })
    await show()
  }

  /** Reads it now, for somebody who has just changed something there. */
  const readAgain = async (calendar: CalendarRow): Promise<OutsideState> => {
    const state = await ask('read_again', { calendar: calendar.id })
    await show()
    //// SAFETY: what read_again returns (suite/calendar/outside.py).
    return state as OutsideState
  }

  return { services, follow, readAgain }
}
