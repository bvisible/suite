//// Neoffice — added file (no upstream equivalent): which files of the Drive open in one of our Craft editors (NeoWrite, NeoSheet,
//// NeoSlides, NeoPDF; suite/drive/wopi/craft.py, EDITORS). The page asks the server which editor takes the file
//// (get_craft_editor_config); this says only whether it is worth asking, so that a photo or a text file is not.

/** The types an editor writes back, by extension: the file is saved in place. */
const NATIVE = /\.(docx|xlsx|pptx|pdf)$/i
/** The types an editor imports (suite/drive/wopi/craft.py, EDITORS `imports`): it opens them, and saves as its own type. */
const IMPORTED = /\.(xls|xlsb|ods|csv|tsv|doc|odt|rtf)$/i
/** What the Drive shows as text whatever its type: a .csv or a .tsv is data first, read as text when no editor takes it. */
const TEXT_DATA = /\.(csv|tsv)$/i

interface Named {
  title?: string | null
  file_name?: string | null
}

const nameOf = (file: Named | null | undefined) => file?.file_name || file?.title || ''

/** The file is of a type an editor imports: .xls, .csv, .doc, .odt, .rtf… */
export function importsInEditor(file: Named | null | undefined): boolean {
  return IMPORTED.test(nameOf(file))
}

/** The file is worth asking an editor about: a native type, or one an editor imports. */
export function opensInEditor(file: Named | null | undefined): boolean {
  const name = nameOf(file)
  return NATIVE.test(name) || IMPORTED.test(name)
}

/** The file is data in text (.csv, .tsv): when no editor of the site takes it, the page shows it as text. */
export function isTextData(file: Named | null | undefined): boolean {
  return TEXT_DATA.test(nameOf(file))
}

/** The editor to ask for: the PDF editor is not a default of the server, a PDF names it. */
export function requestedEditor(file: Named | null | undefined): string {
  return /\.pdf$/i.test(nameOf(file)) ? 'pdf' : ''
}
