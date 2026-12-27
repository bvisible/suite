// //// Neoffice — added file (no upstream equivalent): tests of the brand's app icons Suite draws (maintenance#1316).
import fs from 'node:fs'
import path from 'node:path'
import { describe, expect, it } from 'vitest'

import { NEOFFICE_APP_ICONS } from '../neoffice/appIcons'

const root = path.resolve(__dirname, '../..')
const STREAMLINE = '/assets/neoffice_theme/icons/streamline/'

describe("The brand's app icons", () => {
  it("are the theme's Streamline icons, the cockpit's own, and never a file of this repository", () => {
    // Streamline's licence: the files stay in neoffice_theme (private); Suite only names their address.
    const { suite, ...apps } = NEOFFICE_APP_ICONS
    expect(suite).toBe('/assets/neoffice_theme/images/neoffice_icon.png')
    for (const [app, url] of Object.entries(apps))
      expect(url, app).toMatch(/^\/assets\/neoffice_theme\/icons\/streamline\/[a-z-]+\.svg$/)
    expect(fs.existsSync(path.join(root, 'src/assets/neoffice'))).toBe(false)
  })

  it('match the names the theme gives them (neoffice_app_icons)', () => {
    expect(NEOFFICE_APP_ICONS).toMatchObject({
      drive: `${STREAMLINE}cloud-folder.svg`,
      calendar: `${STREAMLINE}calendar.svg`,
      meet: `${STREAMLINE}video-camera.svg`,
      mail: `${STREAMLINE}envelope.svg`,
      sheets: `${STREAMLINE}table.svg`,
      slides: `${STREAMLINE}monitor.svg`,
      writer: `${STREAMLINE}document.svg`,
      settings: `${STREAMLINE}gear.svg`,
    })
  })

  it('turn white in the dark theme, the clay staying clay', () => {
    const css = fs.readFileSync(path.join(root, 'src/index.css'), 'utf8')
    expect(css).toMatch(
      /\[data-theme='dark'\] img\[src\*='\/icons\/streamline\/'\][^{]*\{\s*filter: invert\(1\) hue-rotate\(180deg\);/,
    )
  })
})
