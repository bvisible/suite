//// Neoffice — added file (no upstream equivalent): the colours a calendar may be given, as a picker lists them, and the one
//// it starts on (utils/palette.ts, 24.12.2026). Red and bright orange are not among them: they say « late ».
import { calendarColor, type CalendarRow } from '@/apps/calendar/utils/calendars'
import {
  CALENDAR_COLORS,
  colorName,
  nextColor,
  type CalendarColorName,
} from '@/apps/calendar/utils/palette'
import { translate as __ } from '@/platform/translation'

/**
 * What the picker opens on: the colour the calendar wears (one offered before is read as its neighbour), or for a new
 * calendar the first one nobody in the list wears.
 */
export const startingColor = (
  calendar: CalendarRow | undefined,
  rows: Parameters<typeof nextColor>[0] | undefined,
): string => {
  const worn = calendar ? calendarColor([calendar], calendar.name) : nextColor(rows ?? [])
  const name = colorName(worn)
  return CALENDAR_COLORS.find((color) => color.name === name)?.light ?? worn
}

/** The twelve, then somebody's own colour when the calendar wears one. */
export const colorChoices = (own?: string): { label: string; value: string }[] => {
  const labels: Record<CalendarColorName, string> = {
    blue: __('Blue'),
    violet: __('Violet'),
    green: __('Green'),
    pink: __('Pink'),
    burgundy: __('Burgundy'),
    brown: __('Brown'),
    //// Neoffice — a context: « Canard », its name in our design system; Writer's own is « Sarcelle ».
    teal: __('Teal', undefined, 'Calendars'),
    ochre: __('Ochre'),
    plum: __('Plum'),
    olive: __('Olive'),
    slate: __('Slate'),
    taupe: __('Taupe'),
  }
  const choices = CALENDAR_COLORS.map(({ name, light }) => ({
    label: labels[name],
    value: String(light),
  }))
  return !own || choices.some(({ value }) => value === own)
    ? choices
    : [...choices, { label: __('Custom'), value: own }]
}
