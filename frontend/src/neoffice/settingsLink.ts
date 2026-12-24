//// Neoffice — added file (no upstream equivalent): an address opens a page of the settings (`?settings=<its id>`, as in
//// /calendar?settings=calendar.calendars). Neodesk's gear and the ERP's own links lead there; upstream has no address for
//// its settings, a window drawn over the page.
import { watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { openSettings, type SettingsTabId } from '@/platform/settings'

export function useSettingsLink(): void {
  const route = useRoute()
  const router = useRouter()

  watch(
    () => route.query.settings,
    (asked) => {
      if (typeof asked !== 'string' || !asked) return
      // SAFETY: a page that does not exist, or that the person may not see, opens the first one of the area
      // (resolveSettingsTab, shell/settings/settings.ts).
      openSettings(asked as SettingsTabId)
      // The window is open: a reload, or a copy of the address, does not open it again.
      const { settings: _opened, ...query } = route.query
      void router.replace({ query, hash: route.hash })
    },
    { immediate: true },
  )
}
