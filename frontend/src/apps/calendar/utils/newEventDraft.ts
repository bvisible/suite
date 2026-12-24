import { newGuest } from '@/apps/calendar/utils'
import dayjs from '@/apps/calendar/utils/dayjs'

export interface NewEventDraft {
  title?: string
  participants?: readonly { email: string; name?: string }[]
  start?: DraftMoment
  end?: DraftMoment
}

export interface DraftMoment {
  date: string
  time?: string
}

export interface CreatedEvent {
  id: string
  account: string
  date: string
}

export const draftGuests = (draft: NewEventDraft | undefined) =>
  (draft?.participants ?? []).map((person) => newGuest(person.email, person.name))

const lower = (address: string) => address.toLowerCase()

export const withoutReader = <P extends { email: string }>(
  participants: readonly P[],
  ownAddresses: readonly string[],
  organizer?: string,
): P[] => {
  const own = new Set(ownAddresses.map(lower))
  return participants.filter(
    (person) => !own.has(lower(person.email)) || lower(person.email) === lower(organizer ?? ''),
  )
}

export const seatOrganizer = <O extends { email: string }, P extends { email: string }>(
  participants: readonly P[],
  organizer: O,
): (O | P)[] => [
  organizer,
  ...participants.filter((person) => lower(person.email) !== lower(organizer.email)),
]

export interface NewEventTimes {
  isAllDay: boolean
  startDate: string
  startTime: string
  endDate: string
  endTime: string
}

//// Neoffice — the hour proposed when none is named, with its day: after eleven at night the next hour is the first of
//// tomorrow, and upstream kept today's date with it, a midnight already gone.
export const proposedStart = (date: string, now = dayjs()) => {
  if (!dayjs(date).isSame(now, 'day')) return { date, time: '10:00' }
  const next = now.add(1, 'hour').startOf('hour')
  return { date: next.format('YYYY-MM-DD'), time: next.format('HH:mm') }
}

export const newEventTimes = (
  draft: NewEventDraft | undefined,
  slot: { date: string; time: string; isAllDay: boolean },
  minutes: number,
): NewEventTimes => {
  const slotEnd = dayjs(slot.time, 'HH:mm').add(minutes, 'minute').format('HH:mm')
  //// Neoffice — past midnight the end is on the next day: upstream kept the day of the slot, so an event at 23:00 ended
  //// before it began and the window took it back by a day. A whole day ends with its own day, hours included.
  const endsOn = dayjs(`${slot.date}T${slot.time}`).add(minutes, 'minute').format('YYYY-MM-DD')
  const wholeDayEnd = endsOn > slot.date ? '23:59' : slotEnd
  const start = draft?.start
  if (!start)
    return {
      isAllDay: slot.isAllDay,
      startDate: slot.date,
      startTime: slot.time,
      //// Neoffice — see `endsOn`, above.
      endDate: slot.isAllDay ? slot.date : endsOn,
      endTime: slot.isAllDay ? wholeDayEnd : slotEnd,
    }
  if (!start.time) {
    const last = draft?.end?.date
    return {
      isAllDay: true,
      startDate: start.date,
      startTime: slot.time,
      endDate: last && last > start.date ? last : start.date,
      //// Neoffice — see `endsOn`, above.
      endTime: wholeDayEnd,
    }
  }
  const startsAt = dayjs(`${start.date}T${start.time}`)
  const named = draft?.end?.time ? dayjs(`${draft.end.date}T${draft.end.time}`) : undefined
  const endsAt = named?.isAfter(startsAt) ? named : startsAt.add(minutes, 'minute')
  return {
    isAllDay: false,
    startDate: startsAt.format('YYYY-MM-DD'),
    startTime: startsAt.format('HH:mm'),
    endDate: endsAt.format('YYYY-MM-DD'),
    endTime: endsAt.format('HH:mm'),
  }
}
