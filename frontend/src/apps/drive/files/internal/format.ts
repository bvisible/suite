//// Neoffice — the age of a row is read through the catalog (« Just now », « 5 min ago », « Yesterday » were English).
import { translate as __ } from '@/platform/translation'

const UNITS = ['B', 'KB', 'MB', 'GB', 'TB'] as const

//// Neoffice — the account's language (the `lang` the page is served with), not the browser's: a French account read
//// « Oct 14, 2026 » in the Drive on an English browser (maintenance#1321). Where the page declares none, the browser's.
function pageLocale(): string | undefined {
  return typeof document === 'undefined' ? undefined : document.documentElement.lang || undefined
}

export function formatBytes(
  bytes: number,
  { roundUp = false, locale }: { roundUp?: boolean; locale?: string } = {},
): string {
  if (!Number.isFinite(bytes) || bytes < 0) return '—'
  let value = bytes
  let unit = 0
  while (value >= 1024 && unit < UNITS.length - 1) {
    value /= 1024
    unit += 1
  }
  const scale = unit === 0 || value >= 100 ? 1 : 10
  let rounded = (roundUp ? Math.ceil(value * scale - 1e-9) : Math.round(value * scale)) / scale
  if (rounded >= 1024 && unit < UNITS.length - 1) {
    rounded = 1
    unit += 1
  }
  //// Neoffice — the account's language (see `pageLocale` above).
  return `${new Intl.NumberFormat(locale ?? pageLocale(), { maximumFractionDigits: 1 }).format(rounded)} ${UNITS[unit]}`
}

export function formatModified(value: string | null, now = new Date()): string {
  const date = parseDate(value)
  if (!date) return value ?? '—'
  const minutes = Math.floor((now.getTime() - date.getTime()) / 60_000)
  const days = calendarDaysBetween(date, now)
  if (days === 0 && minutes >= 0) {
    //// Neoffice — through the catalog: this text was English on the page of a French account.
    if (minutes < 1) return __('Just now')
    if (minutes < 60) return __('{0} min ago', [minutes])
    return __('{0} hr ago', [Math.floor(minutes / 60)])
  }
  //// Neoffice — through the catalog: this text was English on the page of a French account.
  if (days === 1) return __('Yesterday')
  const sameYear = date.getFullYear() === now.getFullYear()
  return new Intl.DateTimeFormat(
    //// Neoffice — the account's language (see `pageLocale` above).
    pageLocale(),
    sameYear ? { month: 'short', day: 'numeric' } : { dateStyle: 'medium' },
  ).format(date)
}

export function formatDate(value: string | null): string {
  const date = parseDate(value)
  if (!date) return value ?? '—'
  //// Neoffice — the account's language (see `pageLocale` above).
  return new Intl.DateTimeFormat(pageLocale(), { dateStyle: 'medium', timeStyle: 'short' }).format(
    date,
  )
}

function calendarDaysBetween(from: Date, to: Date): number {
  const start = new Date(from.getFullYear(), from.getMonth(), from.getDate())
  const end = new Date(to.getFullYear(), to.getMonth(), to.getDate())
  return Math.round((end.getTime() - start.getTime()) / 86_400_000)
}

function parseDate(value: string | null): Date | null {
  if (!value) return null
  const date = new Date(value)
  return Number.isFinite(date.getTime()) ? date : null
}
