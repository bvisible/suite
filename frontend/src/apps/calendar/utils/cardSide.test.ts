//// Neoffice — added file (no upstream equivalent): tests of cardSide.ts.
import { describe, expect, it } from 'vitest'

import { besideTheMenu } from './cardSide'

const box = (left: number, width: number) => ({ left, right: left + width })

describe('the side the card of an event opens on, in the week and the month', () => {
  // the page beside the menu of Neoffice, in a window of 1440
  const page = box(281, 1159)

  it('keeps the left where the card has its room on the page', () => {
    expect(besideTheMenu(box(812, 146), page, 1440)).toBe('left')
    expect(besideTheMenu(box(1265, 146), page, 1440)).toBe('left')
  })

  it('takes the right where the left would lay it over the menu', () => {
    expect(besideTheMenu(box(358, 146), page, 1440)).toBe('right')
    expect(besideTheMenu(box(510, 146), page, 1440)).toBe('right')
  })

  it('keeps the left where neither side has the room: over the menu rather than out of the window', () => {
    expect(besideTheMenu(box(560, 60), box(281, 579), 860)).toBe('left')
  })
})
