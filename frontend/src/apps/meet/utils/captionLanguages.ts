//// Neoffice — added file (no upstream equivalent): the languages the captions of a call can be read in. The call server
//// knows the same six (`sfu-server/src/captions/boxClient.ts` of bvisible/meet) and refuses any other.

/** Each language under its own name: the person looks for theirs, whatever the language of the page. */
export const CAPTION_LANGUAGES = [
  { code: 'fr', label: 'Français' },
  { code: 'de', label: 'Deutsch' },
  { code: 'it', label: 'Italiano' },
  { code: 'en', label: 'English' },
  { code: 'es', label: 'Español' },
  { code: 'pt', label: 'Português' },
] as const

/** `original`: as it is spoken, without a translation. */
export type CaptionLanguage = 'original' | (typeof CAPTION_LANGUAGES)[number]['code']
