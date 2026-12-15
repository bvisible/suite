//// Neoffice — added file (no upstream equivalent): the Neoffice menu around Drive, Meet, Calendar and the home.
import { describe, expect, it, vi } from 'vitest'
import { effectScope } from 'vue'

import {
  cockpitAppFor,
  cockpitContextFor,
  registerCockpitContext,
  useCockpitContext,
} from '@/neoffice/cockpit'
import { useHomeCockpit } from '@/neoffice/cockpitHome'

vi.mock('vue-router', () => ({ useRoute: () => ({ name: 'home' }) }))

describe('the Neoffice menu around Drive, Meet, Calendar and the home', () => {
  it('frames the three areas of the collection and the home, and none of the others', () => {
    expect(cockpitAppFor('files')?.name).toBe('drive')
    expect(cockpitAppFor('meet')?.name).toBe('meet')
    expect(cockpitAppFor('calendar')?.name).toBe('calendar')
    // the home, the « Home » tab of a phone, lights the Drive's icon: no icon of its own in the row of the apps
    expect(cockpitAppFor('home')).toEqual(cockpitAppFor('files'))
    // Mail, People and Admin keep upstream's rail
    for (const area of ['mail', 'people', 'admin', undefined])
      expect(cockpitAppFor(area)).toBeNull()
  })

  it('gives each framed area the logo of its Neoffice icon', () => {
    for (const area of ['home', 'files', 'meet', 'calendar'])
      expect(cockpitAppFor(area)?.logo).toMatch(
        /^\/assets\/neoffice_theme\/icons\/streamline\/.+\.svg$/,
      )
  })

  it('shows an empty list for an area that has not said what goes in its menu yet', () => {
    expect(cockpitContextFor('nobody')).toEqual({ nav: [], footer: null })
  })

  it('lists on the home the page itself, then My files and Recent of the Drive, then the settings', () => {
    const [places, settings] = useHomeCockpit()().nav
    expect(places.items.map((item) => [item.route, !!item.active])).toEqual([
      ['/suite/home', true],
      ['/drive', false],
      ['/drive/recent', false],
    ])
    expect(settings.items).toHaveLength(1)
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
