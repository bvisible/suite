//// Neoffice — added file (no upstream equivalent): the languages the captions of a call can be read in. The call server
//// knows the same six (`sfu-server/src/captions/boxClient.ts` of bvisible/meet) and refuses any other.

/**
 * Each language under its own name: the person looks for theirs, whatever the language of the page. Not a `label`: the
 * build translates every value of that name (neoffice-i18n-core.mjs), and « English » became « Anglais » in the list.
 */
export const CAPTION_LANGUAGES = [
  { code: 'fr', ownName: 'Français' },
  { code: 'de', ownName: 'Deutsch' },
  { code: 'it', ownName: 'Italiano' },
  { code: 'en', ownName: 'English' },
  { code: 'es', ownName: 'Español' },
  { code: 'pt', ownName: 'Português' },
] as const

/** `original`: as it is spoken, without a translation. */
export type CaptionLanguage = 'original' | (typeof CAPTION_LANGUAGES)[number]['code']
