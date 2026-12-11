//// Neoffice — `null` too: the idiom of frappe's own __(), which our code uses when it gives a context and no values
//// (`__('Open', null, 'Action')`), and what env.d.ts declares for the page's global __.
export type Replacement = Array<string | number> | Record<string, string | number> | null

export function format(message: string, replace?: Replacement): string {
  if (!replace || typeof replace !== 'object') return message
  return message.replace(/\{([^}]+)\}/g, (match, key: string) => {
    const value = Array.isArray(replace) ? replace[Number(key)] : replace[key]
    return value === undefined ? match : String(value)
  })
}
