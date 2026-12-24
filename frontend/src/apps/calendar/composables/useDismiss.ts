//// Neoffice — added file (no upstream equivalent). One click in an empty hour opens the window of a new event. The second
//// click of a double click, which is how other calendars ask for an event, lands beside that window and closed it at once.

import { watch, type Ref } from 'vue'

/** How long two clicks are still one double click: the default of macOS and of Windows. */
export const DOUBLE_CLICK = 500

/** Leaves the window on a click beside it, unless that click is the second half of the one that opened it. */
export function useDismiss(show: Ref<boolean | undefined>, leave: () => void) {
  let openedAt = 0
  watch(show, (open) => open && (openedAt = Date.now()), { immediate: true, flush: 'sync' })
  return () => {
    if (Date.now() - openedAt >= DOUBLE_CLICK) leave()
  }
}
