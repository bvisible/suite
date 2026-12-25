//// Neoffice — added file (no upstream equivalent): what the desk's upload window offers once Drive has added its Library
//// (suite/public/js/ff_integration.bundle.js). A caller that turns the file browser off itself gets a window on this device
//// alone; everybody else keeps the Library, right after « My device » (neoffice-maintenance#3593).
import { readFileSync } from 'node:fs'
import path from 'node:path'
import vm from 'node:vm'
import { expect, it } from 'vitest'

const BUNDLE =
  process.env.FF_INTEGRATION ||
  path.resolve(__dirname, '../../../suite/public/js/ff_integration.bundle.js')

type Options = { disable_file_browser?: boolean }

async function desk() {
  class FileUploader {
    static UploadOptions: { label: string }[] = []
    opts: Options
    offered: string[]
    wrapper: HTMLElement
    constructor(opts: Options = {}) {
      this.opts = opts
      this.offered = new.target.UploadOptions.map((o) => o.label)
      this.wrapper = document.createElement('div')
      for (const label of ['My Device', 'Camera', ...this.offered]) {
        const button = document.createElement('button')
        button.className = 'btn-file-upload'
        button.textContent = label
        this.wrapper.append(button)
      }
    }
  }
  const frappe = { require: async () => {}, ui: { FileUploader } }
  const source = readFileSync(BUNDLE, 'utf8').replace(/^import .*$/gm, '')
  vm.runInNewContext(source, { frappe, __: (text: string) => text })
  await new Promise((resolve) => setTimeout(resolve, 0))
  expect(frappe.ui.FileUploader).not.toBe(FileUploader)
  return (opts?: Options) => {
    const uploader = new frappe.ui.FileUploader(opts)
    const buttons = Array.from(uploader.wrapper.children, (button) => button.textContent)
    return { opts: uploader.opts, buttons }
  }
}

it('offers the Library second, in place of the file browser of Frappe, to a caller that says nothing', async () => {
  const open = await desk()
  const { opts, buttons } = open({})
  expect(buttons).toEqual(['My Device', 'Library', 'Camera'])
  expect(opts.disable_file_browser).toBe(true)
})

it('offers no Library to a caller that turns the file browser off itself', async () => {
  const open = await desk()
  const { opts, buttons } = open({ disable_file_browser: true })
  expect(buttons).toEqual(['My Device', 'Camera'])
  expect(opts.disable_file_browser).toBe(true)
})

it('keeps the Library for the next window, and beside the file browser of who asks for both', async () => {
  const open = await desk()
  open({ disable_file_browser: true })
  expect(open().buttons).toContain('Library')
  const { opts, buttons } = open({ disable_file_browser: false })
  expect(buttons).toContain('Library')
  expect(opts.disable_file_browser).toBe(false)
})
