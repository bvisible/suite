//// Neoffice — added file (no upstream equivalent): the Neoffice menu around Drive, Meet and Calendar.
import { describe, expect, it } from 'vitest'
import { effectScope } from 'vue'

import {
  cockpitAppFor,
  cockpitContextFor,
  registerCockpitContext,
  useCockpitContext,
} from '@/neoffice/cockpit'

describe('the Neoffice menu around Drive, Meet and Calendar', () => {
  it('frames the three areas of the collection and none of the others', () => {
    expect(cockpitAppFor('files')?.name).toBe('drive')
    expect(cockpitAppFor('meet')?.name).toBe('meet')
    expect(cockpitAppFor('calendar')?.name).toBe('calendar')
    // Mail, People, Admin and Home keep upstream's rail
    for (const area of ['mail', 'people', 'admin', 'home', undefined])
      expect(cockpitAppFor(area)).toBeNull()
  })

  it('gives each framed area the logo of its Neoffice icon', () => {
    for (const area of ['files', 'meet', 'calendar'])
      expect(cockpitAppFor(area)?.logo).toMatch(
        /^\/assets\/neoffice_theme\/icons\/streamline\/.+\.svg$/,
      )
  })

  it('shows an empty list for an area that has not said what goes in its menu yet', () => {
    expect(cockpitContextFor('nobody')).toEqual({ nav: [], footer: null })
  })

  it('reads what an area registered, as it is at the time of the reading', () => {
    let label = 'First'
    const stop = registerCockpitContext('probe', () => ({
      nav: [{ items: [{ label }] }],
      footer: null,
    }))
    expect(cockpitContextFor('probe').nav[0].items[0].label).toBe('First')
    label = 'Second'
    expect(cockpitContextFor('probe').nav[0].items[0].label).toBe('Second')
    stop()
    expect(cockpitContextFor('probe').nav).toEqual([])
  })

  it('drops an area’s list with the component that registered it', () => {
    const scope = effectScope()
    scope.run(() =>
      useCockpitContext('probe-scope', () => ({ nav: [{ items: [] }], footer: null })),
    )
    expect(cockpitContextFor('probe-scope').nav).toHaveLength(1)
    scope.stop()
    expect(cockpitContextFor('probe-scope').nav).toEqual([])
  })

  it('keeps the newest list when two components register for one area, and does not let the older one remove it', () => {
    const stopFirst = registerCockpitContext('probe-two', () => ({
      nav: [],
      footer: { label: 'one' },
    }))
    const stopSecond = registerCockpitContext('probe-two', () => ({
      nav: [],
      footer: { label: 'two' },
    }))
    expect(cockpitContextFor('probe-two').footer?.label).toBe('two')
    stopFirst()
    expect(cockpitContextFor('probe-two').footer?.label).toBe('two')
    stopSecond()
    expect(cockpitContextFor('probe-two').footer).toBeNull()
  })
})
