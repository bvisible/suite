import { createSharedComposable, useNow } from '@vueuse/core'

import { userStore } from '@/apps/mail/stores/user'
import dayjs from '@/apps/mail/utils/dayjs'
import { userTimeZone } from '@/platform/time-zone'

const LOCAL_INPUT_FORMAT = 'YYYY-MM-DDTHH:mm'
const UTC_FORMAT = 'YYYY-MM-DDTHH:mm:ss[Z]'

export { userTimeZone }

export const inUserTimeZone = (value: string) => dayjs.utc(value).tz(userTimeZone())

//// Neoffice — dayjs' localized format, in the reader's language (maintenance#1321); upstream wrote US patterns.
export const formatDateTime = (value?: string | null, format = 'lll'): string =>
  value ? inUserTimeZone(value).format(format) : ''

export const useMinuteClock = createSharedComposable(() => useNow({ interval: 60_000 }))

export const isToday = (value: string, now: Date = new Date()): boolean =>
  inUserTimeZone(value).isSame(dayjs(now).tz(userTimeZone()), 'day')

export const formatMessageTime = (value: string, now: Date = new Date()): string => {
  const at = inUserTimeZone(value)
  const today = dayjs(now).tz(userTimeZone())
  //// Neoffice — `LT` below, the reader's clock, not upstream's US `h:mm A` (maintenance#1321): « 14:30 » in French.
  const time = at.format('LT')
  if (at.isSame(today, 'day')) return time
  if (at.isSame(today.subtract(1, 'day'), 'day')) return __('Yesterday, {0}', [time])
  //// Neoffice — `LT`, the reader's clock (maintenance#1321).
  return at.format(at.isSame(today, 'year') ? 'D MMM, LT' : 'D MMM YYYY, LT')
}

export const formatListTime = (value: string, now: Date = new Date()): string => {
  const at = inUserTimeZone(value)
  const today = dayjs(now).tz(userTimeZone())
  //// Neoffice — `LT`, the reader's clock (maintenance#1321).
  if (at.isSame(today, 'day')) return at.format('LT')
  if (at.isSame(today.subtract(1, 'day'), 'day')) return __('Yesterday')
  return at.format(at.isSame(today, 'year') ? 'D MMM' : 'D MMM YYYY')
}

export const describeReminderTime = (value: string, now: Date = new Date()): string => {
  const at = inUserTimeZone(value)
  //// Neoffice — `LT`, the reader's clock (maintenance#1321).
  return __('Reminder set for {0}', [at.format(isToday(value, now) ? 'LT' : 'MMM D, LT')])
}

//// Neoffice — `LT`, the reader's clock (maintenance#1321).
export const formatClockTime = (value: string): string => inUserTimeZone(value).format('LT')

export const formatFullDateTime = (value: string): string => {
  const at = inUserTimeZone(value)
  //// Neoffice — `LT`, the reader's clock (maintenance#1321).
  return __('{0} at {1}', [at.format('dddd, D MMMM YYYY'), at.format('LT')])
}

export const fromNow = (value?: string | null): string => (value ? dayjs.utc(value).fromNow() : '')

export const toLocalInput = (value?: string | null): string =>
  value ? inUserTimeZone(value).format(LOCAL_INPUT_FORMAT) : ''

export const fromLocalInput = (value?: string | null): string =>
  value ? dayjs.tz(value, userTimeZone()).utc().format(UTC_FORMAT) : ''

export const systemTimeZone = (): string => {
  const { userResource } = userStore()
  return userResource.data?.system_time_zone || dayjs.tz.guess()
}

//// Neoffice — dayjs' localized format, in the reader's language (maintenance#1321); upstream wrote US patterns.
export const formatSystemDateTime = (value?: string | null, format = 'lll'): string =>
  value ? dayjs.tz(value, systemTimeZone()).tz(userTimeZone()).format(format) : ''

export const toSystemDateTime = (value?: string | null): string =>
  value ? dayjs.tz(value, userTimeZone()).tz(systemTimeZone()).format('YYYY-MM-DD HH:mm:ss') : ''

export const utcDayStart = (date?: string | null): string =>
  date ? dayjs.tz(date, userTimeZone()).startOf('day').utc().format(UTC_FORMAT) : ''

export const utcDayEnd = (date?: string | null): string =>
  date ? dayjs.tz(date, userTimeZone()).endOf('day').utc().format(UTC_FORMAT) : ''

export const utcNow = (): string => dayjs.utc().format(UTC_FORMAT)

export const utcFromNow = (amount: number, unit: 'day' | 'hour' | 'minute'): string =>
  dayjs.utc().add(amount, unit).format(UTC_FORMAT)
