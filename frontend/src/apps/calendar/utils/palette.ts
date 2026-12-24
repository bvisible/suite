//// Neoffice — added file (no upstream equivalent): the twelve colours of the calendars, as the server says them
//// (suite/calendar/palette.py, asked on 24.12.2026). Upstream's seven are frappe-ui's, two of them hard to tell apart;
//// these are the ones Neodesk and the plannings draw, with a shade of their own in dark (palette.css); color.ts gives them
//// to frappe-ui's grid. test_palette.py holds this table to the server's, palette.test.ts the sheet to this table.
import '@/apps/calendar/utils/palette.css'

/** In the order a new calendar takes them. */
export const CALENDAR_COLORS = [
  { name: 'blue', light: '#2F7DE1', dark: '#3C94F4' },
  { name: 'violet', light: '#5B3FD0', dark: '#8767F1' },
  { name: 'green', light: '#0AA145', dark: '#0AB45E' },
  { name: 'pink', light: '#D45BB0', dark: '#F2A2DE' },
  { name: 'burgundy', light: '#7A184D', dark: '#E95C9E' },
  { name: 'brown', light: '#74421C', dark: '#B08A62' },
  { name: 'teal', light: '#1F7F86', dark: '#1DA6A8' },
  { name: 'ochre', light: '#B8790B', dark: '#E9AB1F' },
  { name: 'plum', light: '#8C569E', dark: '#B585D0' },
  { name: 'olive', light: '#647B1E', dark: '#98CA5A' },
  { name: 'slate', light: '#33526E', dark: '#8AB2DD' },
  { name: 'taupe', light: '#8A8072', dark: '#CEBEAD' },
] as const

export type CalendarColorName = (typeof CALENDAR_COLORS)[number]['name']

/** What was offered before, read as its nearest neighbour. */
export const FORMER_COLORS = {
  '#30a66d': 'green',
  '#0289f7': 'blue',
  '#6846e3': 'violet',
  '#db7706': 'ochre',
  '#e34aa6': 'pink',
  '#3bbde5': 'teal',
  '#e86c13': 'brown',
  '#d68a59': 'blue',
  amber: 'ochre',
  yellow: 'ochre',
  cyan: 'teal',
  orange: 'brown',
  purple: 'violet',
  red: 'burgundy',
  gray: 'taupe',
  grey: 'taupe',
} as const satisfies Record<string, CalendarColorName>

/** A date that is late: red, which no calendar can take. */
export const LATE_COLOR = 'late'

const NAMES = CALENDAR_COLORS.map(({ name }) => name)
const BY_VALUE = new Map<string, CalendarColorName>([
  ...Object.entries(FORMER_COLORS),
  ...CALENDAR_COLORS.map(({ name, light }) => [light.toLowerCase(), name] as const),
])

/** The colour of the palette a stored colour is, or is read as; nothing for a colour of somebody's own. */
export const colorName = (color?: string | null): CalendarColorName | undefined => {
  const value = String(color ?? '')
    .trim()
    .toLowerCase()
  const hex = /^#[0-9a-f]{8}$/.test(value) ? value.slice(0, 7) : value
  return NAMES.find((name) => name === value) ?? BY_VALUE.get(hex)
}

type Worn = { palette?: string | null; virtual?: number; empty?: number }

/**
 * The colour offered to a new calendar: the first nobody wears, avoiding the dates of Neoffice that are drawn (`empty`
 * ones are not) while another is left.
 * Past twelve calendars, the one worn the least.
 */
export const nextColor = (rows: readonly Worn[]): CalendarColorName => {
  const worn = (some: readonly Worn[]) => some.map((row) => colorName(row.palette))
  const calendars = worn(rows.filter((row) => !row.virtual))
  for (const taken of [worn(rows.filter((row) => !row.empty)), calendars]) {
    const free = NAMES.find((name) => !taken.includes(name))
    if (free) return free
  }
  const count = (name: string) => calendars.filter((other) => other === name).length
  return NAMES.reduce((least, name) => (count(name) < count(least) ? name : least))
}
