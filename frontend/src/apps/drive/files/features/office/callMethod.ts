//// Neoffice — added file (no upstream equivalent): a whitelisted method of ours (suite/drive/wopi/craft.py and editor.py),
//// called by name with the page's session. Those methods are not in the Drive's generated contract (`api.drive.*`), which
//// describes upstream's own endpoints only; they answer `message` as every Frappe method does, and the errors the server
//// raises come back as the sentence it wrote.

interface FrappeAnswer {
  message?: unknown
  _server_messages?: string
  exception?: string
}

function sentenceOf(body: FrappeAnswer): string {
  if (!body._server_messages) return ''
  try {
    const messages = JSON.parse(body._server_messages) as string[]
    return String((JSON.parse(messages[0] ?? '{}') as { message?: string }).message ?? '')
  } catch {
    return ''
  }
}

export class MethodError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message)
  }
}

/** Call `method` (a dotted path of this site) with `args`; resolve to what it answers, reject with `MethodError`. */
export async function callMethod<T = Record<string, unknown>>(
  method: string,
  args: Record<string, string | number | boolean | null | undefined> = {},
): Promise<T> {
  const response = await fetch(`/api/method/${method}`, {
    method: 'POST',
    credentials: 'same-origin',
    headers: {
      'Content-Type': 'application/json',
      Accept: 'application/json',
      'X-Frappe-CSRF-Token': window.csrf_token ?? '',
    },
    body: JSON.stringify(args),
  })
  const body = (await response.json().catch(() => ({}))) as FrappeAnswer
  if (!response.ok)
    throw new MethodError(sentenceOf(body) || `HTTP ${response.status}`, response.status)
  return body.message as T
}
