//// Neoffice — added file (no upstream equivalent): what this browser had hidden before the choice was kept on the server
//// (suite/calendar/shown.py).
import { beforeEach, describe, expect, it } from 'vitest'

import { takeHiddenHere } from '@/apps/calendar/utils/calendars'

describe('takeHiddenHere', () => {
  beforeEach(() => localStorage.clear())

  it('says what this browser hid, under either name it was kept, and forgets it', () => {
    localStorage.setItem('calendar-hidden-shared', '["acc|archive"]')
    localStorage.setItem('calendar-shared-visibility', '{"acc|team":0,"acc|sales":1}')
    expect(takeHiddenHere(localStorage)).toEqual(['acc|archive', 'acc|team'])
    expect(takeHiddenHere(localStorage)).toEqual([])
  })

  it('says nothing of what it cannot read', () => {
    localStorage.setItem('calendar-hidden-shared', '{not json')
    localStorage.setItem('calendar-shared-visibility', 'null')
    expect(takeHiddenHere(localStorage)).toEqual([])
  })
})
