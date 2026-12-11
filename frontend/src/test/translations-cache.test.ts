// //// Neoffice — added file (no upstream equivalent): the reader's catalogue is the page's (maintenance#1392).
//
// www/suite.py puts the reader's catalogue on window.translatedMessages before any script runs. Upstream v0.1.0 reads
// it when @/platform/translation loads, then asks the site for the same catalogue once (frappe.translate.get_boot_translations).
// The old pattern — a `translations` resource cached in the browser, which frappe-ui restored over the page's catalogue
// so that a new translation never showed until the browser's storage was cleared — is gone from upstream. A merge
// that brings it back, in any app, fails here.
import fs from 'node:fs'
import path from 'node:path'
import { describe, expect, it } from 'vitest'

const SRC = path.resolve(__dirname, '..')

function sources(dir: string): string[] {
  return fs.readdirSync(dir, { withFileTypes: true }).flatMap((entry) => {
    const full = path.join(dir, entry.name)
    if (entry.isDirectory()) return sources(full)
    return /\.(ts|js|vue)$/.test(entry.name) && !/\.test\.(ts|js)$/.test(entry.name) ? [full] : []
  })
}

describe("the page's catalogue is never replaced by a cached one", () => {
  it('keeps no cached translations resource in any app', () => {
    const cached = sources(SRC).filter((file) =>
      /cache:\s*['"]translations['"]/.test(fs.readFileSync(file, 'utf8')),
    )
    expect(cached.map((file) => path.relative(SRC, file))).toEqual([])
  })

  it('starts from the catalogue of the page', () => {
    const source = fs.readFileSync(path.join(SRC, 'platform/translation/translate.ts'), 'utf8')
    expect(source).toMatch(/window\.translatedMessages/)
  })
})
