import dayjs from 'dayjs/esm'
//// Neoffice — see its use below.
import advancedFormat from 'dayjs/esm/plugin/advancedFormat'
import customParseFormat from 'dayjs/esm/plugin/customParseFormat'
import duration from 'dayjs/esm/plugin/duration'
import isSameOrAfter from 'dayjs/esm/plugin/isSameOrAfter'
import isSameOrBefore from 'dayjs/esm/plugin/isSameOrBefore'
import isToday from 'dayjs/esm/plugin/isToday'
import isYesterday from 'dayjs/esm/plugin/isYesterday'
import localizedFormat from 'dayjs/esm/plugin/localizedFormat'
import relativeTime from 'dayjs/esm/plugin/relativeTime'
import timezone from 'dayjs/esm/plugin/timezone'
import updateLocale from 'dayjs/esm/plugin/updateLocale'
import utc from 'dayjs/esm/plugin/utc'

dayjs.extend(updateLocale)
dayjs.extend(customParseFormat)
dayjs.extend(relativeTime)
dayjs.extend(localizedFormat)
dayjs.extend(isToday)
dayjs.extend(isYesterday)
dayjs.extend(isSameOrBefore)
dayjs.extend(isSameOrAfter)
dayjs.extend(utc)
dayjs.extend(timezone)
dayjs.extend(duration)
//// Neoffice — `Do`, a day of the month in the reader's language: « 1er », « 24 », « 24th » (utils/format.ts).
dayjs.extend(advancedFormat)

export default dayjs
