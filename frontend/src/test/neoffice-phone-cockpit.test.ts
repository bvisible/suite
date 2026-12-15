//// Neoffice — added file (no upstream equivalent): pins that the Neoffice menu frames Drive, Meet and Calendar on a
//// phone as it does on a desktop (osiris, 15.12). The phone shell had only upstream's bottom bar: a phone left in Drive
//// or Meet had no way to the ERP, NeoMail or the other apps, which the menu's last row gives in every Neoffice app.
import fs from 'node:fs'
import path from 'node:path'
import { describe, expect, it } from 'vitest'

const root = path.resolve(__dirname, '../..')
const read = (file: string) => fs.readFileSync(path.join(root, file), 'utf8')

describe('the Neoffice menu on a phone', () => {
  const shell = read('src/shell/ShellLayout.vue')
  const phoneStart = shell.indexOf(`<div v-else :class="cockpitShown ? 'suite-phone-cockpit'`)
  const phone = shell.slice(phoneStart, shell.indexOf('</template>', phoneStart))

  it('puts the menu bar above the phone shell, for the areas the menu frames', () => {
    expect(phoneStart).toBeGreaterThan(-1)
    const bar = phone.indexOf(
      '<CockpitFrame v-if="cockpitShown && cockpitAreaId" :area="cockpitAreaId" />',
    )
    expect(bar).toBeGreaterThan(-1)
    expect(bar).toBeLessThan(phone.indexOf('<MobileShell'))
  })

  it('leaves the phone shell and its bottom bar as upstream has them, with no box of their own, where the menu is not drawn', () => {
    expect(phone).toContain(`:class="cockpitShown ? 'suite-phone-cockpit-body' : 'contents'"`)
    expect(phone).toContain('<MobileNav')
    expect(phone).toContain('activeArea.phoneNav')
  })

  it('makes the phone shell fill the box under the bar, not the screen (it is fixed to the screen upstream)', () => {
    const style = shell.slice(shell.indexOf('<style scoped>'))
    expect(style).toMatch(
      /\.suite-phone-cockpit-body\s+:deep\(\[data-slot='mobile-shell'\]\)\s*\{\s*position: absolute;/,
    )
    expect(style).toMatch(
      /\.suite-phone-cockpit\s*\{\s*position: fixed;\s*inset: 0;\s*display: flex;\s*flex-direction: column;/,
    )
  })

  it('keeps the desktop rail where it was', () => {
    expect(shell).toContain('<template v-if="cockpitShown && cockpitAreaId" #rail>')
  })
})
