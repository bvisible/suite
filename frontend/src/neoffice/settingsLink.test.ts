//// Neoffice — added file (no upstream equivalent): an address that opens a page of the settings (settingsLink.ts).
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { effectScope, nextTick, reactive, type EffectScope } from 'vue'

import { useSettingsLink } from '@/neoffice/settingsLink'
import { settingsTab, showSettings } from '@/platform/settings'

const route = reactive<{ query: Record<string, string>; hash: string }>({ query: {}, hash: '' })
const replace = vi.fn(async (to: { query: Record<string, string> }) => {
  route.query = to.query
})
vi.mock('vue-router', () => ({ useRoute: () => route, useRouter: () => ({ replace }) }))

let scope: EffectScope
const arrive = (query: Record<string, string>) => {
  route.query = query
  scope.run(() => useSettingsLink())
}

beforeEach(() => {
  scope = effectScope()
  showSettings.value = false
  settingsTab.value = undefined
  replace.mockClear()
})
afterEach(() => scope.stop())

it('opens the page the address names, and leaves the rest of the address as it was', () => {
  arrive({ settings: 'calendar.calendars', event: 'e1' })
  expect([showSettings.value, settingsTab.value]).toEqual([true, 'calendar.calendars'])
  expect(replace).toHaveBeenCalledWith({ query: { event: 'e1' }, hash: '' })
})

it('opens it from a link followed inside the page too, once each time', async () => {
  arrive({})
  expect(showSettings.value).toBe(false)

  route.query = { settings: 'calendar.dates' }
  await nextTick()
  expect(settingsTab.value).toBe('calendar.dates')

  showSettings.value = false
  await nextTick()
  expect(showSettings.value).toBe(false)
  expect(replace).toHaveBeenCalledTimes(1)
})

it('opens nothing for an ordinary address', () => {
  arrive({ q: 'settings' })
  expect(showSettings.value).toBe(false)
  expect(replace).not.toHaveBeenCalled()
})
