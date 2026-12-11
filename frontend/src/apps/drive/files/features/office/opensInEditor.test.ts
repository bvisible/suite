//// Neoffice — added file (no upstream equivalent): which files the file page asks an editor of ours about (opensInEditor.ts).
import { describe, expect, it } from 'vitest'

import { importsInEditor, isTextData, opensInEditor, requestedEditor } from './opensInEditor'

describe('opensInEditor', () => {
  it('is true for an Office file and for a PDF, by type or by name', () => {
    expect(opensInEditor({ file_name: 'a.docx' })).toBe(true)
    expect(opensInEditor({ file_name: 'a.pdf' })).toBe(true)
    expect(opensInEditor({ title: 'Facture.PDF' })).toBe(true)
  })

  it('is false for an image, a name with no extension and nothing', () => {
    expect(opensInEditor({ file_name: 'a.png' })).toBe(false)
    expect(opensInEditor({ file_name: 'pdf' })).toBe(false)
    expect(opensInEditor(null)).toBe(false)
  })

  it('asks for the PDF editor by name for a PDF only, and reads a .csv or .tsv as data in text', () => {
    expect(requestedEditor({ title: 'a.pdf' })).toBe('pdf')
    expect(requestedEditor({ title: 'a.docx' })).toBe('')
    expect(isTextData({ title: 'export.CSV' })).toBe(true)
    expect(isTextData({ title: 'a.xlsx' })).toBe(false)
  })

  it('is true for a type an editor imports, which the Drive files as text or under no type it previews', () => {
    for (const file_name of [
      'export.csv',
      'export.TSV',
      'book.xlsb',
      'letter.rtf',
      'old.xls',
      'old.doc',
      'a.odt',
      'a.ods',
    ]) {
      expect(opensInEditor({ file_name }), file_name).toBe(true)
      expect(importsInEditor({ file_name }), file_name).toBe(true)
    }
    expect(importsInEditor({ title: 'export.csv' })).toBe(true)
  })

  it('does not take a native type, another type, or a folder for an import', () => {
    for (const file_name of ['a.docx', 'a.xlsx', 'a.pptx', 'a.pdf', 'a.txt', 'a.ppt', 'csv']) {
      expect(importsInEditor({ file_name }), file_name).toBe(false)
    }
    expect(importsInEditor(null)).toBe(false)
  })
})
