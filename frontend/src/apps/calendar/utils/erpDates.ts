//// Neoffice — added file (no upstream equivalent): the dates of the ERP, read-only in the calendar (maintenance#1428).
//// Suite's calendar adds them to the list of calendars and to the events (suite/calendar/sources.py): a calendar or an
//// event with `virtual` set. This is how the page tells them apart from the person's own, and what it does with them.

export const isErpCalendar = (calendar: any): boolean => !!calendar?.virtual

export const isErpEvent = (event: any): boolean => !!event?.virtual

/** The lists of dates the menu shows: those that hold at least one, whatever its day. The others wait in the settings. */
export const listedDates = <T extends { virtual?: number; empty?: number }>(
  calendars: readonly T[] | undefined,
): T[] => (calendars ?? []).filter((calendar) => isErpCalendar(calendar) && !calendar.empty)

/**
 * Where the document of a date opens: a page of the desk. Only a path of this site is followed, whatever the server
 * says (an address of another site, or a script, would be an open door).
 */
export const erpEventRoute = (event: any): string => {
  const route = String(event?.route || '')
  return /^\/app\/[^\s]*$/.test(route) ? route : ''
}
