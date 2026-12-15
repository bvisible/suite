// //// Neoffice — added file (no upstream equivalent): what the Suite's home puts in the Neoffice menu (see cockpit.ts).
// //// The home has no area sidebar upstream; the menu gets the page itself and the two places of the Drive it shows.
import { useRoute } from 'vue-router'

import { cockpitSettingsSection, type CockpitContext } from '@/neoffice/cockpit'
import { translate as __ } from '@/platform/translation'

export function useHomeCockpit(): () => CockpitContext {
  const route = useRoute()
  return () => ({
    nav: [
      {
        items: [
          {
            label: __('Home'),
            icon: 'lucide-home',
            route: '/suite/home',
            active: route.name === 'home',
          },
          { label: __('My files'), icon: 'lucide-folder', route: '/drive' },
          { label: __('Recent'), icon: 'lucide-clock', route: '/drive/recent' },
        ],
      },
      cockpitSettingsSection(),
    ],
    footer: null,
  })
}
