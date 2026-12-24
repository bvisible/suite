import { CalendarColorMap } from 'frappe-ui/experimental'

//// Neoffice — the twelve colours of the calendars, and the red of what is late (utils/palette.ts): upstream looked a
//// hex up in its own seven and drew a calendar without a colour in green. Blue is the first of ours.
import {
  CALENDAR_COLORS,
  colorName,
  FORMER_COLORS,
  LATE_COLOR,
} from '@/apps/calendar/utils/palette'

//// Neoffice — frappe-ui's grid draws an event in a name of its colour map: the twelve are added to it under the names the
//// rows carry, each in light and dark by its variable (utils/palette.css).
const wash = (color: string, share: number) =>
  `color-mix(in srgb, ${color} ${share}%, var(--surface-base))`

for (const { name } of CALENDAR_COLORS) {
  const color = `var(--neo-cal-${name})`
  CalendarColorMap[name] = {
    color,
    border: color,
    subtext: 'var(--ink-gray-6)',
    bg: wash(color, 12),
    bgActive: wash(color, 20),
  }
}
CalendarColorMap[LATE_COLOR] = {
  color: 'var(--ink-red-6)',
  border: 'var(--ink-red-6)',
  subtext: 'var(--ink-gray-6)',
  bg: 'var(--surface-red-1)',
  bgActive: 'var(--surface-red-2)',
}

//// Neoffice — the names the grid itself puts on the hexes offered before (its own map of them): the same neighbours.
for (const [former, name] of Object.entries(FORMER_COLORS))
  if (CalendarColorMap[former]) CalendarColorMap[former] = CalendarColorMap[name]

export const eventColor = (color?: string | null): string => {
  const named = color ? CalendarColorMap[colorName(color) ?? color] : undefined
  if (named) return named.color
  if (color && /^(#|rgb|hsl|oklch|var\()/i.test(color)) return color
  //// Neoffice — upstream: green.
  return CalendarColorMap.blue.color
}
