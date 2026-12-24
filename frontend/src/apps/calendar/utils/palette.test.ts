//// Neoffice — added file (no upstream equivalent): tests of palette.ts, the twelve colours of the calendars.
import { readFileSync } from 'node:fs'
import path from 'node:path'
import { describe, expect, it } from 'vitest'

import { eventColor } from '@/apps/calendar/utils/color'
import {
  CALENDAR_COLORS,
  colorName,
  FORMER_COLORS,
  LATE_COLOR,
  nextColor,
} from '@/apps/calendar/utils/palette'

const sheet = readFileSync(path.join(__dirname, 'palette.css'), 'utf8')
const [light, dark] = sheet.split("[data-theme='dark']")

describe('the twelve colours', () => {
  it('are drawn from the sheet, in light and in dark', () => {
    for (const color of CALENDAR_COLORS) {
      expect(light).toContain(`--neo-cal-${color.name}: ${color.light.toLowerCase()};`)
      expect(dark).toContain(`--neo-cal-${color.name}: ${color.dark.toLowerCase()};`)
    }
  })

  it('are known to the grid by their names, each in its own variable', () => {
    for (const { name } of CALENDAR_COLORS) expect(eventColor(name)).toBe(`var(--neo-cal-${name})`)
  })
})

describe('reading a colour', () => {
  it('knows its own, by name or by hex', () => {
    expect(colorName('slate')).toBe('slate')
    expect(colorName('#33526E')).toBe('slate')
    expect(colorName('#33526eff')).toBe('slate')
  })

  it('reads a colour offered before as its neighbour', () => {
    expect(colorName('#db7706')).toBe('ochre')
    expect(colorName('orange')).toBe('brown')
    for (const name of Object.values(FORMER_COLORS))
      expect(CALENDAR_COLORS.map((color) => color.name)).toContain(name)
  })

  it('leaves a colour of somebody else alone, and says nothing of none', () => {
    expect(colorName('#336699')).toBeUndefined()
    expect(colorName('')).toBeUndefined()
    expect(colorName(null)).toBeUndefined()
  })
})

describe('eventColor', () => {
  it('draws a colour of the palette in its variable, so dark has its own shade', () => {
    expect(eventColor('#D45BB0')).toBe('var(--neo-cal-pink)')
    expect(eventColor('#e34aa6')).toBe('var(--neo-cal-pink)')
  })

  it("keeps somebody's own colour, and draws in blue what has none", () => {
    expect(eventColor('#336699')).toBe('#336699')
    expect(eventColor(undefined)).toBe('var(--neo-cal-blue)')
    expect(eventColor('nonsense')).toBe('var(--neo-cal-blue)')
  })

  it('draws what is late in red, a colour no calendar can take', () => {
    expect(eventColor(LATE_COLOR)).toBe('var(--ink-red-6)')
    expect(CALENDAR_COLORS.map((color) => color.name)).not.toContain(LATE_COLOR)
  })
})

describe('nextColor', () => {
  const row = (color: string, more = {}) => ({ palette: color, ...more })

  it('is the first colour nobody wears', () => {
    expect(nextColor([])).toBe('blue')
    expect(nextColor([row('blue'), row('violet')])).toBe('green')
  })

  it('avoids the dates of Neoffice while another is left', () => {
    expect(nextColor([row('blue'), row('violet', { virtual: 1 })])).toBe('green')
    const everything = CALENDAR_COLORS.map(({ name }) => row(name, { virtual: 1 }))
    expect(nextColor([row('blue'), ...everything])).toBe('violet')
  })

  it('counts no list without a date: it is not drawn', () => {
    expect(nextColor([row('blue'), row('violet', { virtual: 1, empty: 1 })])).toBe('violet')
  })

  it('takes the colour worn the least once all twelve are', () => {
    const everything = CALENDAR_COLORS.map(({ name }) => row(name))
    expect(nextColor([...everything, row('blue')])).toBe('violet')
  })
})
