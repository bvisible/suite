// //// Neoffice — added file (no upstream equivalent): the language a page is served in, for the dates and numbers the
// //// browser writes (maintenance#1321).

/** The account's language (the `lang` the page is served with), not the browser's: a French account read « Oct 14, 2026 »
 *  on an English browser. Where the page declares none, the browser's. */
export const pageLocale = (): string | undefined =>
  typeof document === 'undefined' ? undefined : document.documentElement.lang || undefined
