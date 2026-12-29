//// Neoffice — added file (no upstream equivalent).
import { describe, expect, it } from 'vitest'

// @ts-expect-error plain JS, read by the build too
import { isInScope, transformSource } from '../../../../neoffice-i18n-core.mjs'
import source from './captionLanguages.ts?raw'

const FILE = '/suite/frontend/src/apps/meet/utils/captionLanguages.ts'

describe('the languages of the captions', () => {
  it('keep their own names in every page: the build translates nothing of this file', () => {
    expect(isInScope(FILE)).toBe(true)
    expect(source).toContain("'English'")
    expect(transformSource(source, FILE).changed).toBe(false)
  })
})
