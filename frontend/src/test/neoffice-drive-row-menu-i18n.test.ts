//// Neoffice — added file (no upstream equivalent): pins the words of Drive's row menu and of its « Ouvrir » buttons that
//// the build's reading of plain labels does not reach (osiris, 15.12): a ternary of two words stayed English, and "Open"
//// alone is the status « Ouvert » in the French catalogue.
import fs from 'node:fs'
import path from 'node:path'
import { describe, expect, it } from 'vitest'

const root = path.resolve(__dirname, '../..')
const read = (file: string) => fs.readFileSync(path.join(root, file), 'utf8')

describe("the words of Drive's row menu", () => {
  const page = read('src/apps/drive/files/pages/FilesPage.vue')
  const menu = page.slice(page.indexOf('function rowMenuOptions'))

  it('says Star and Unstar through the catalogue, as the build does not read a ternary', () => {
    expect(menu).toContain(`label: row.favourite ? __('Unstar') : __('Star'),`)
    expect(menu).not.toContain(`row.favourite ? 'Unstar' : 'Star'`)
  })

  it('says the verb Open with its Action context, never the status', () => {
    expect(menu).toContain(`label: __('Open', null, 'Action'),`)
    expect(page).toContain(`confirmLabel: __('Open', null, 'Action'),`)
    expect(read('src/apps/drive/files/features/UnlockScreen.vue')).toContain(
      `:label="__('Open', null, 'Action')"`,
    )
    expect(menu).not.toContain(`label: 'Open',`)
  })
})
