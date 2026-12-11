//// Neoffice — added file (no upstream equivalent): the button of a reminder's toast (maintenance#1387).
import { describe, expect, it, vi } from 'vitest'

import { showReminderToast } from './reminders'

const { message, translate } = vi.hoisted(() => ({
  message: vi.fn(),
  translate: vi.fn((text: string) => text),
}))
vi.mock('frappe-ui', () => ({ toast: { message } }))
vi.mock('@/platform/translation', () => ({ translate }))

describe('showReminderToast', () => {
  it('names its button with the verb, not with the status that shares its English word', () => {
    // "Open" alone is a status in the catalogues ("Ouvert"); the verb is "Open" in the Action context
    // ("Ouvrir"), as Drive's own button asks for it.
    showReminderToast(
      { title: 'Inventaire', body: 'jeu. 5 nov. à 08:00', path: '/calendar' },
      vi.fn(),
    )

    expect(message).toHaveBeenCalledOnce()
    expect(translate).toHaveBeenCalledWith('Open', null, 'Action')
  })
})
