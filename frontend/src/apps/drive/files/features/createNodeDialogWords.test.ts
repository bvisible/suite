//// Neoffice — added file (no upstream equivalent): the window that makes a folder or a link speaks the account's
//// language, its title included (neoffice-maintenance#1354).
import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'

import { describe, expect, it } from 'vitest'

const source = readFileSync(resolve(__dirname, 'CreateNodeDialog.vue'), 'utf8')

describe('the words of the window that makes a folder or a link', () => {
  it('builds no sentence in English from the kind', () => {
    expect(source).not.toMatch(/`(New|Untitled|Could not)[^`]*\$\{/)
  })

  it('takes each of them from the catalog', () => {
    for (const words of [
      'New folder',
      'New link',
      'Untitled folder',
      'Enter a name.',
      'Enter a full URL, starting with https://.',
      'Could not create this folder.',
      'Could not create this link.',
    ])
      expect(source).toContain(`__('${words}')`)
  })
})
