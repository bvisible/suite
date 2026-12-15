// //// Neoffice — added file (no upstream equivalent): what Meet puts in the Neoffice menu (see cockpit.ts).
// //// Meet has no area sidebar upstream; the menu gets its home, and the Calendar beside it as before the merge.
import { useRoute } from 'vue-router'

import { cockpitSettingsSection, type CockpitContext } from '@/neoffice/cockpit'
import { useSession } from '@/platform/session'
import { translate as __ } from '@/platform/translation'

export function useMeetCockpit(): () => CockpitContext {
  const route = useRoute()
  const session = useSession()
  return () => ({
    nav: [
      {
        label: 'Meet',
        items: [
          {
            label: __('Home'),
            icon: 'lucide-home',
            route: '/meet',
            active: route.name === 'meet-home',
          },
          ...(session.capabilities.value.calendar
            ? [{ label: __('Calendar'), icon: 'lucide-calendar', route: '/calendar' }]
            : []),
        ],
      },
      cockpitSettingsSection(),
    ],
    footer: null,
  })
}
