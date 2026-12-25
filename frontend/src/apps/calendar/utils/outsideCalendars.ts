//// Neoffice — added file (no upstream equivalent): a calendar of Google, Outlook or Apple the person follows
//// (suite/calendar/outside.py): where it comes from, when it was last read, and what the page says of it.
import { translate as __ } from '@/platform/translation'

export interface OutsideState {
  service: string
  read_at: string | null
  trouble: string
}

const MINUTE = 60_000
const HOUR = 60 * MINUTE
const DAY = 24 * HOUR

/** How long ago, in the reader's words: « il y a 6 min », « hier ». */
export const timeSince = (at: string | null, now = Date.now()): string => {
  const ago = now - Date.parse(at ?? '')
  if (Number.isNaN(ago)) return ''
  if (ago < MINUTE) return __('just now', null, 'Calendars')
  const say = new Intl.RelativeTimeFormat(document.documentElement.lang || undefined, {
    numeric: 'auto',
    style: 'short',
  })
  if (ago < HOUR) return say.format(-Math.floor(ago / MINUTE), 'minute')
  if (ago < DAY) return say.format(-Math.floor(ago / HOUR), 'hour')
  return say.format(-Math.floor(ago / DAY), 'day')
}

/** What the settings say of it: read every quarter of an hour, or since when it is not. */
export const outsideStanding = ({ read_at, trouble }: OutsideState, now = Date.now()): string => {
  const since = timeSince(read_at, now)
  if (trouble) return since ? __('Last read {0}', [since]) : __('Not read yet')
  return since ? __('To read, read again {0}', [since]) : __('To read')
}

/** Whether the menu warns: an address that misses one reading answers the next one most of the time. */
export const isLate = ({ read_at, trouble }: OutsideState, now = Date.now()): boolean =>
  !!trouble && !(now - Date.parse(read_at ?? '') < HOUR)

export interface OutsideService {
  service: string
  /** On its button. */
  label: string
  title: string
  /** What to do there, before pasting the address here, in that service's own words. */
  steps: string[]
  /** Where the first step is done, on a computer. */
  page?: { label: string; href: string }
}

export const outsideServices = (): OutsideService[] => [
  {
    service: 'Google',
    label: __('Google'),
    title: __('Add your Google calendar'),
    //// https://support.google.com/calendar/answer/37648
    page: {
      label: __('Open Google Calendar'),
      href: 'https://calendar.google.com/calendar/u/0/r/settings',
    },
    steps: [
      __('On a computer, open the settings of Google Calendar.'),
      __(
        'On the left, under “Settings for my calendars”, click the name of your calendar, then “Integrate calendar”.',
      ),
      __('Copy the link under “Secret address in iCal format”.'),
    ],
  },
  {
    service: 'Outlook',
    label: __('Outlook'),
    title: __('Add your Outlook calendar'),
    steps: [
      __('In Outlook on the web, open the settings, Calendar, then “Shared calendars”.'),
      __('Publish your calendar with all its details, then copy the ICS link.'),
    ],
  },
  {
    service: 'iCloud',
    label: __('Apple'),
    title: __('Add your Apple calendar'),
    steps: [
      __('On your iPhone or your Mac, open the sharing of your iCloud calendar.'),
      __('Turn on “Public Calendar”, then copy its link.'),
    ],
  },
  {
    service: 'Other',
    label: __('Another address', null, 'Calendars'),
    title: __('Add another calendar'),
    steps: [__('Copy the iCal address of the calendar. It often ends in .ics.')],
  },
]
