//// Neoffice — added file (no upstream equivalent): what the event window says of an overlap. French has another word for
//// one more event than for several (« et un autre », « et 2 autres »), so each has its own sentence.
import { afterEach, beforeEach, expect, it, vi } from 'vitest'
import { createApp, h } from 'vue'

import ConflictNote from './ConflictNote.vue'

vi.mock('@/apps/calendar/composables/useAvailability', () => ({ conflictWhen: () => '10:00' }))

const FRENCH = new Map([
  ['Overlaps {0}, {1}', 'Chevauche {0}, {1}'],
  ['Overlaps {0}, {1}, and one more', 'Chevauche {0}, {1} et un autre'],
  ['Overlaps {0}, {1}, and {2} more', 'Chevauche {0}, {1} et {2} autres'],
])
let app: ReturnType<typeof createApp>

beforeEach(() => {
  window.__ = (text: string, values?: unknown) =>
    (FRENCH.get(text) ?? text).replace(/\{(\d+)\}/g, (_, index) =>
      String([values].flat()[Number(index)]),
    )
})
afterEach(() => app.unmount())

it.each([
  [1, 'Chevauche Séance, 10:00'],
  [2, 'Chevauche Séance, 10:00 et un autre'],
  [3, 'Chevauche Séance, 10:00 et 2 autres'],
])('names the first overlap and counts the others: %i', (count, said) => {
  const root = document.createElement('div')
  const conflicts = Array.from({ length: count }, () => ({
    title: 'Séance',
    account: 'mine',
    start: '2026-12-24T10:00:00',
  }))
  app = createApp({ setup: () => () => h(ConflictNote, { conflicts }) })
  app.mount(root)
  expect(root.textContent?.trim()).toBe(said)
})
