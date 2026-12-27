// //// Neoffice — added file (no upstream equivalent): what Drive puts in the Neoffice menu (see cockpit.ts).
// //// The entries of upstream's area sidebar (pages/FilesPanel.vue: the locations, the views, the storage meter), as
// //// the menu draws them. Upstream's sidebar is not drawn while the menu frames the area, so this is the only list.
// //// A file dropped on a sidebar entry (move to the trash, to the organization's files) is not possible from here.
import { computed } from 'vue'
import { useRoute } from 'vue-router'

import { api, useQuery } from '@/api'
import { bootRoots } from '@/apps/drive/client/roots'
import { storageMeter } from '@/apps/drive/files/features/storageMeter'
import {
  locationLabel,
  locationOf,
  type FilesLocation,
} from '@/apps/drive/files/internal/locations'
import { cockpitSettingsSection, type CockpitContext } from '@/neoffice/cockpit'
import { useSession } from '@/platform/session'
import { openSettings } from '@/platform/settings'
import { translate as __ } from '@/platform/translation'

/** `active` keeps the requests asleep while the menu frames another area. */
export function useDriveCockpit(active: () => boolean): () => CockpitContext {
  const route = useRoute()
  const session = useSession()
  const enabled = () => active() && session.status.value === 'authenticated'

  const discovered = useQuery(api.drive.roots.list, () => (enabled() ? {} : false))
  const booted = bootRoots()
  const roots = () => discovered.data ?? booted
  const folderId = computed(() =>
    route.name === 'files-folder' ? String(route.params.node ?? '') : '',
  )
  const folder = useQuery(api.drive.nodes.get, () =>
    enabled() && folderId.value ? { node: folderId.value, expand: 'access,breadcrumbs' } : false,
  )
  const usage = useQuery(api.drive.roots.usage, () => {
    const personal = roots()?.personal?.node
    return enabled() && personal ? { root: personal } : false
  })

  // The same reading of the route as FilesPanel's `current`
  const current = computed<FilesLocation | 'trash' | null>(() => {
    if (route.name === 'files') return 'personal'
    if (route.name === 'files-organization') return 'organization'
    if (route.name === 'files-shared-with-me') return 'shared'
    if (!folderId.value || !folder.data) return null
    if (folder.data.state === 'Trashed') return 'trash'
    //// Neoffice — read through `roots()` (the discovered roots, else the ones the page booted with): with only the query's
    //// answer, a folder of « My files » was read as « Shared with me » for as long as that answer was missing, and the
    //// wrong row stayed lit in the menu.
    return locationOf(folder.data, roots())
  })

  return () => {
    const at = (path: string) => route.path === path
    const meter = usage.data ? storageMeter(usage.data) : null
    return {
      nav: [
        {
          label: __('Locations'),
          items: [
            {
              label: __('My files'),
              icon: 'lucide-folder',
              route: '/drive',
              active: current.value === 'personal',
            },
            ...(roots()?.organization
              ? [
                  {
                    label: locationLabel('organization'),
                    icon: 'lucide-building-2',
                    route: '/drive/organization',
                    active: current.value === 'organization',
                  },
                ]
              : []),
          ],
        },
        {
          label: __('Views'),
          items: [
            {
              label: __('Shared with me'),
              icon: 'lucide-users',
              route: '/drive/shared-with-me',
              active: current.value === 'shared',
            },
            {
              label: __('Recent'),
              icon: 'lucide-clock',
              route: '/drive/recent',
              active: at('/drive/recent'),
            },
            {
              label: __('Starred'),
              icon: 'lucide-star',
              route: '/drive/starred',
              active: at('/drive/starred'),
            },
            {
              label: __('Trash'),
              icon: 'lucide-trash-2',
              route: '/drive/trash',
              active: current.value === 'trash' || at('/drive/trash'),
            },
          ],
        },
        cockpitSettingsSection(),
      ],
      footer: meter
        ? {
            label: __('Storage'),
            sub: meter.label,
            percent: meter.percent ?? undefined,
            onClick: () => openSettings('account.storage'),
          }
        : null,
    }
  }
}
