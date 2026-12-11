//// Neoffice — added file (no upstream equivalent): the blank Office files the Drive's « New » menu offers (.docx, .xlsx,
//// .pptx), which open in our Craft editors (suite/drive/wopi/editor.py, create_office_file). They take the place of upstream's
//// Writer, Sheets and Slides documents in that menu: the suite office replaces them (Jérémy, 11.12.2026).
import { translate as __ } from '@/platform/translation'

export type OfficeKind = 'docx' | 'xlsx' | 'pptx'

/** Whether the Drive's « New » menu still offers upstream's own documents (Writer, Sheets, Slides) next to ours. */
export const DRIVE_OFFERS_UPSTREAM_DOCUMENTS = false

interface OfficeFile {
  kind: OfficeKind
  /** The menu's entry. */
  label: () => string
  /** The title of the dialog that asks for the name. */
  heading: () => string
  /** What the Drive files it under: the icon of the entry follows. */
  mime: string
  icon: string
}

export const OFFICE_FILES: readonly OfficeFile[] = [
  {
    kind: 'docx',
    label: () => __('Document (.docx)'),
    heading: () => __('Create a Document'),
    mime: 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
    icon: 'lucide-file-text',
  },
  {
    kind: 'xlsx',
    label: () => __('Spreadsheet (.xlsx)'),
    heading: () => __('Create a Spreadsheet'),
    mime: 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
    icon: 'lucide-file-spreadsheet',
  },
  {
    kind: 'pptx',
    label: () => __('Presentation (.pptx)'),
    heading: () => __('Create a Presentation'),
    mime: 'application/vnd.openxmlformats-officedocument.presentationml.presentation',
    icon: 'lucide-presentation',
  },
]
