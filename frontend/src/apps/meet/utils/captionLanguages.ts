//// Neoffice — added file (no upstream equivalent): the languages the captions of a call can be read in. The call server
//// knows the same six (`sfu-server/src/captions/boxClient.ts` of bvisible/meet) and refuses any other.
import { translate as __ } from '@/platform/translation'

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

/** The languages the call server translates into, to read and to hear. */
export type SpokenLanguage = (typeof CAPTION_LANGUAGES)[number]['code']

/** `original`: as it is spoken, without a translation. */
export type CaptionLanguage = 'original' | SpokenLanguage

/** The two voices that say a translation. */
export type TranslatedVoice = 'woman' | 'man'

/** What the person hears, in the language of the page. One sentence each: « in French » is not put together alike everywhere. */
export function heardIn(language: SpokenLanguage): string {
  const sentences: Record<SpokenLanguage, string> = {
    fr: __('You hear in French'),
    de: __('You hear in German'),
    it: __('You hear in Italian'),
    en: __('You hear in English'),
    es: __('You hear in Spanish'),
    pt: __('You hear in Portuguese'),
  }
  return sentences[language]
}
