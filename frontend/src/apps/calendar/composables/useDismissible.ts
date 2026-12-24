//// Neoffice — added file (no upstream equivalent). One click in an empty hour opens the window of a new event. The second
//// click of a double click, which is how other calendars ask for an event, lands beside that window and closed it at once.

import { useTimeoutFn } from '@vueuse/core'
import { ref, watch, type Ref } from 'vue'

/** How long two clicks are still one double click: the default of macOS and of Windows. */
export const DOUBLE_CLICK = 500

/** Whether a click beside the window may close it: not until the double click that opened it is over. */
export function useDismissible(show: Ref<boolean | undefined>) {
  const dismissible = ref(false)
  const { start, stop } = useTimeoutFn(() => (dismissible.value = true), DOUBLE_CLICK, {
    immediate: false,
  })
  watch(
    show,
    (open) => {
      dismissible.value = false
      if (open) start()
      else stop()
    },
    { immediate: true, flush: 'sync' },
  )
  return dismissible
}
