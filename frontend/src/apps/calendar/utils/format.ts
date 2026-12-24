import { isEmail } from '@/apps/calendar/utils'
import dayjs from '@/apps/calendar/utils/dayjs'
//// Neoffice — the reader's clock (maintenance#1321).
import { clockTime } from '@/apps/calendar/utils/eventTime'

//// Neoffice — the codes only: upstream kept each day's English name beside its code and wrote it in every language,
//// « Chaque semaine le Monday » (24.12.2026). The name is the reader's, from dayjs.
export const DAY_ORDER = ['su', 'mo', 'tu', 'we', 'th', 'fr', 'sa']

const dayName = (day: string) => {
  const index = DAY_ORDER.indexOf(day)
  //// Neoffice — upstream's table of English names, DAYS_MAP, is gone.
  return index === -1 ? '' : dayjs().day(index).format('dddd')
}

//// Neoffice — its place in the reader's week, which starts on Monday on a French page as the grid does; upstream counts
//// from Sunday in every language (25.12.2026). Exported for the buttons of a weekly repeat.
export const dayIndex = (day: string) => {
  const index = DAY_ORDER.indexOf(day)
  //// Neoffice — see above.
  return index === -1 ? DAY_ORDER.length : (index - dayjs().startOf('week').day() + 7) % 7
}

const getByDayMessage = (byDay?: { day: string; nthOfPeriod?: number }[]) => {
  if (!byDay?.length) return ''
  const [first] = byDay

  //// Neoffice — dayName: the day in the reader's language, here and below.
  if (first.nthOfPeriod === -1) return __(' on the last {0}', [dayName(first.day)])

  //// Neoffice — dayName, as above.
  if (first.nthOfPeriod != null)
    return __(' on the {0} {1}', [getNthLabel(first.nthOfPeriod), dayName(first.day)])

  return __(' on {0}', [
    [...byDay]
      .sort((a, b) => dayIndex(a.day) - dayIndex(b.day))
      //// Neoffice — dayName, as above.
      .map((d) => dayName(d.day))
      .join(', '),
  ])
}

const getByMonthDayMessage = (byMonthDay?: number[]) => {
  if (!byMonthDay?.length) return ''
  const [day] = byMonthDay
  if (day === -1) return __(' on the last day')
  //// Neoffice — `Do`: « le 1er », « le 24 »; upstream wrote « 24th » in every language, and « 21th » in its own.
  return __(' on the {0}', [dayjs('2026-01-01').date(day).format('Do')])
}

//// Neoffice — the rank of a weekday in its month, a word to translate: « le quatrième jeudi », not « le 4th jeudi ».
const getNthLabel = (n: number): string =>
  [
    __('1st', undefined, 'Weekday of the month'),
    __('2nd', undefined, 'Weekday of the month'),
    __('3rd', undefined, 'Weekday of the month'),
    __('4th', undefined, 'Weekday of the month'),
    __('5th', undefined, 'Weekday of the month'),
  ][n - 1] ?? String(n)

export const extractNameFromEmail = (email: string) =>
  isEmail(email)
    ? email
        .split('@')[0]
        .replace(/[._-]/g, ' ')
        .replace(/\b\w/g, (c) => c.toUpperCase())
    : email

const getRepeatFrequencyOptions = (interval: number) => [
  { label: interval === 1 ? __('Year') : __('Years'), value: 'yearly' },
  { label: interval === 1 ? __('Month') : __('Months'), value: 'monthly' },
  { label: interval === 1 ? __('Week') : __('Weeks'), value: 'weekly' },
  { label: interval === 1 ? __('Day') : __('Days'), value: 'daily' },
]

export const getRepeatMessage = (recurrenceRule: RecurrenceRule) => {
  const interval = recurrenceRule?.interval || 1
  const frequency = getRepeatFrequencyOptions(interval).find(
    (option) => option.value === recurrenceRule?.frequency,
  )
  if (!frequency) return ''

  const unit = frequency.label.toLowerCase()
  //// Neoffice — a context for each: some units are feminine in French, « toutes les 2 semaines », and the page reads the words of
  //// every application of the site, where another says « Chaque 2 jours ».
  const everyFew = () =>
    ['weekly', 'yearly'].includes(frequency.value)
      ? __('Every {0} {1}', [interval, unit], 'Weeks and years')
      : //// Neoffice — see above.
        __('Every {0} {1}', [interval, unit], 'Days and months')
  const message = interval === 1 ? __('Every {0}', [unit]) : everyFew()

  const suffix =
    getByDayMessage(recurrenceRule.byDay) || getByMonthDayMessage(recurrenceRule.byMonthDay)

  const fullMessage = `${message}${suffix}`

  if (recurrenceRule?.until) {
    //// Neoffice — `ll`, in the reader's language (maintenance#1321), upstream: 'MMM DD, YYYY'; and a context, as above: another
    //// application says « jusqu'à {1} », of an hour.
    const lastDay = dayjs(recurrenceRule.until.replace(/Z$/, '')).format('ll')
    return __('{0} until {1}', [fullMessage, lastDay], 'Repetition')
  }
  if (recurrenceRule?.count) return __('{0}, {1} times', [fullMessage, recurrenceRule.count])

  return fullMessage
}

export interface RecurrenceRule {
  frequency: 'daily' | 'weekly' | 'monthly' | 'yearly'
  interval: number
  byDay?: { day: string; nthOfPeriod?: number }[]
  byMonthDay?: number[]
  until?: string
  count?: number
}

export interface EventAlert {
  type: string
  action?: string
  number?: number
  unit?: string
  direction?: number
  relative_to?: string
  date?: string
  time?: string
}

export const formatAlertPhrase = (alert: EventAlert) => {
  const action = alert.action === 'Email' ? __('Email') : __('Notification')

  if (alert.type === 'AbsoluteTrigger')
    return (
      `${action} ` +
      __('on {0} at {1}', [
        dayjs(alert.date).format('D MMM'),
        //// Neoffice — clockTime: « le 8 sept. à 14:00 », upstream's « 2:00 pm » for an English reader only (maintenance#1321).
        clockTime(dayjs(`${alert.date}T${alert.time}`)),
      ])
    )

  const number = Math.abs(alert.number ?? 0)
  if (!number) return `${action} ${__('at time of event')}`

  const units = new Map<string, [string, string]>([
    ['weeks', [__('week'), __('weeks')]],
    ['days', [__('day'), __('days')]],
    ['hours', [__('hour'), __('hours')]],
    //// Neoffice — a context: two applications of ours say « minutes » of a meeting, « 10 procès-verbal avant le début ».
    ['minutes', [__('minute'), __('minutes', undefined, 'Length of time')]],
  ])

  const [singular, plural] = units.get(alert.unit ?? 'minutes') ?? units.get('minutes')!
  const unit = number === 1 ? singular : plural

  if (alert.relative_to === 'End')
    return (
      `${action} ` +
      (alert.direction === 1
        ? __('{0} {1} after end', [number, unit])
        : __('{0} {1} before end', [number, unit]))
    )

  return (
    `${action} ` +
    (alert.direction === 1
      ? __('{0} {1} after start', [number, unit])
      : __('{0} {1} before start', [number, unit]))
  )
}

export const weekSpanLabel = (start: string | Date, end: string | Date) => {
  const from = dayjs(start)
  const to = dayjs(end)
  //// Neoffice — the day first for a reader who writes it so, « 21 – 27 déc. »: upstream wrote « déc. 21 – 27 » (24.12.2026).
  const oneMonth = to.isSame(from, 'month')
  const label = /^\d/.test(from.format('ll'))
    ? `${from.format(oneMonth ? 'D' : 'D MMM')} – ${to.format('D MMM')}`
    : `${from.format('MMM D')} – ${to.format(oneMonth ? 'D' : 'MMM D')}`
  return { label, year: to.format('YYYY') }
}
