//// Neoffice — added file (no upstream equivalent): a translation's context (maintenance#1387).
//// Since v0.1.0 the catalogue is read once, when @/platform/translation loads (window.translatedMessages, put on the page
//// by www/suite.py), then replaced by the one the site sends: the test sets it through the module's own setter.
import { afterEach, describe, expect, it } from 'vitest'

import { setCatalog } from '@/platform/translation/translate'

import { translate } from './translation'

describe('translate', () => {
  afterEach(() => {
    setCatalog({})
  })

  it("takes the context's own translation first, as frappe's __() does", () => {
    // The catalogue keys a context as "msgid:context": the status "Open" is "Ouvert", the verb is "Ouvrir".
    setCatalog({ Open: 'Ouvert', 'Open:Action': 'Ouvrir' })
    expect(translate('Open', null, 'Action')).toBe('Ouvrir')
    expect(translate('Open')).toBe('Ouvert')
  })

  it('falls back to the message without its context, then to the message itself', () => {
    setCatalog({ Close: 'Fermer' })
    expect(translate('Close', null, 'Action')).toBe('Fermer')
    expect(translate('Archive', null, 'Action')).toBe('Archive')
  })

  it('still fills the placeholders of a translation found by its context', () => {
    setCatalog({ '{0} at {1}:Alert': '{0} à {1}' })
    expect(translate('{0} at {1}', ['sam. 10 oct.', '11:00'], 'Alert')).toBe('sam. 10 oct. à 11:00')
  })
})
