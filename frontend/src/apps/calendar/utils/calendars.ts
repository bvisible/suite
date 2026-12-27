//// Neoffice — see `outside` below.
import type { OutsideState } from '@/apps/calendar/utils/outsideCalendars'

export type CalendarRow = {
  name: string
  account: string
  id: string
  _name: string
  color?: string | null
  default: 0 | 1
  visible: 0 | 1
  may_write_all: 0 | 1
  may_delete: 0 | 1
  //// Neoffice — who it is shared with (suite/calendar/api), for the mark in the sidebar; and the colour the server
  //// says it wears (suite/calendar/palette.py): its name, empty for a colour set by another application, and what to draw.
  share_with?: readonly { _name?: string; may_write_all?: unknown }[]
  owner_name?: string
  palette?: string
  //// Neoffice — one the person follows at Google, Outlook or Apple (suite/calendar/outside.py): when it was read.
  outside?: OutsideState
  color_light?: string
  color_dark?: string
  //// Neoffice — a list of the dates of Neoffice (suite/calendar/sources.py): whether it holds one at all, whose it shows.
  virtual?: number
  empty?: number
  scope?: string
  scoped?: number
}

export const calendarsByOwner = <T extends Pick<CalendarRow, 'account'>>(
  calendars: readonly T[],
  account: string,
) => ({
  own: calendars.filter((calendar) => calendar.account === account),
  shared: calendars.filter((calendar) => calendar.account !== account && !isFromFrappe(calendar)),
  frappe: calendars.filter(isFromFrappe),
})

export const calendarLabel = (calendar: { _name?: string }) => {
  const match = /^(.*?)\s*\(([^()]*@[^()]*)\)$/.exec(calendar._name || '')
  return match ? { label: match[1], email: match[2] } : { label: calendar._name ?? '', email: '' }
}

export const EXTERNAL_ACCOUNT = 'external'
export const FRAPPE_ACCOUNT = 'frappe'
export const FRAPPE_HOLIDAYS = 'holidays'
export const FRAPPE_LEAVE = 'leave'

export const isFromFrappe = (row: { account?: string }) => row.account === FRAPPE_ACCOUNT

export const drawnAsDraft = (event: {
  account?: string
  draft?: unknown
  status?: string | null
}) => !!event.draft || (isFromFrappe(event) && event.status === 'Tentative')

//// Neoffice — whether a calendar that is not one's own is shown is kept with the person (suite/calendar/shown.py), for
//// Neodesk and every browser. Upstream kept it in this one, under two names in turn: what was hidden here, for the
//// server to be told once.
const HIDDEN_HERE_KEYS = ['calendar-hidden-shared', 'calendar-shared-visibility'] as const

export const takeHiddenHere = (storage: Pick<Storage, 'getItem' | 'removeItem'>): string[] =>
  HIDDEN_HERE_KEYS.flatMap((key) => {
    const kept = storage.getItem(key)
    storage.removeItem(key)
    try {
      const value: unknown = JSON.parse(kept ?? '[]')
      if (Array.isArray(value)) return value.map(String)
      return Object.entries(value ?? {}).flatMap(([name, visible]) => (visible === 0 ? [name] : []))
    } catch {
      return []
    }
  })

export const onShownCalendar = (calendars: CalendarRow[] | undefined) => {
  const shown = new Set(calendars?.filter((cal) => cal.visible).map((cal) => cal.name))
  return (event: { calendars: readonly ({ calendar: string } | string)[] }): boolean =>
    event.calendars.some((c) => shown.has(typeof c === 'string' ? c : c.calendar))
}

//// Neoffice — the server says which colour each calendar wears (suite/calendar/palette.py), so that Neodesk and this page
//// draw the same. Upstream offered seven colours from here and gave a calendar without one a colour by its rank.
export const calendarColor = (calendars: CalendarRow[] | undefined, name: string): string => {
  const row = calendars?.find((cal) => cal.name === name)
  return row?.palette || row?.color_light || row?.color || 'blue'
}

export const defaultCalendar = (calendars: CalendarRow[] | undefined): CalendarRow | undefined => {
  const writable = calendars?.filter((cal) => cal.may_write_all)
  return writable?.find((cal) => cal.default) ?? writable?.[0]
}

export function isDeletableCalendar(calendar: CalendarRow) {
  return !calendar.default && !!calendar.may_delete
}

//// Neoffice — a calendar kept in Neoffice (suite/calendar/local.py) has no mailbox: nobody is written to from it, its
//// owner's or that of a colleague who shares it.
export const isKeptInNeoffice = (account?: string | null) => !!account?.startsWith('local-')

export const destinationOptions = <T extends { value: string; writable: boolean }>(
  options: T[],
  current?: string,
): T[] => options.filter((option) => option.writable || option.value === current)

export const canEditEvent = (
  //// Neoffice — `privacy`: see below.
  event: { calendars?: { calendar: string }[]; privacy?: string | null },
  calendars: CalendarRow[] | undefined,
): boolean => {
  const rows = (event.calendars ?? []).map((c) => calendars?.find((cal) => cal.name === c.calendar))
  //// Neoffice — what a colleague marked private in a calendar they share is busy time for the others, not theirs to change.
  const isPrivate = !!event.privacy && event.privacy !== 'Public'
  if (isPrivate && rows.length && rows.every((row) => row?.owner_name)) return false
  return !rows.length || rows.some((row) => !row || row.may_write_all)
}
