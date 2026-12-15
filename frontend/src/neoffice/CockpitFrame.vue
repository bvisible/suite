<!-- //// Neoffice — added file (no upstream equivalent): the Neoffice menu in place of the rail and the area's sidebar
     on Drive, Meet, Calendar and the Suite's home (see neoffice/cockpit.ts). It sits where the rail sat, as the first child of the
     shell's row: the menu frames that row (warm background, the content as a floating panel), as it did in each
     app before the unified shell. -->
<template>
  <NeoCockpitBridge
    v-if="app"
    :surface-app="app"
    :context-nav="context.nav"
    :context-footer="context.footer ?? undefined"
    :navigate="navigate"
    :on-search="openPalette"
    :search-kbd="searchShortcut"
    @failed="cockpitFailed = true"
  />
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRouter } from 'vue-router'

import {
  cockpitAppFor,
  cockpitContextFor,
  cockpitFailed,
  useCockpitContext,
} from '@/neoffice/cockpit'
import { useDriveCockpit } from '@/neoffice/cockpitDrive'
import { useHomeCockpit } from '@/neoffice/cockpitHome'
import { useMeetCockpit } from '@/neoffice/cockpitMeet'
import NeoCockpitBridge from '@/shell/NeoCockpitBridge.vue'
import { useRootStore } from '@/stores/root'

const props = defineProps<{ area: string }>()

const router = useRouter()
const root = useRootStore()

useCockpitContext(
  'files',
  useDriveCockpit(() => props.area === 'files'),
)
useCockpitContext('meet', useMeetCockpit())
useCockpitContext('home', useHomeCockpit())

const app = computed(() => cockpitAppFor(props.area))
const context = computed(() => cockpitContextFor(props.area))

const navigate = (to: string) => void router.push(to)
// The search box opens the suite's command palette, as the rail's does
const openPalette = () => {
  root.paletteOpen = true
}
const searchShortcut = /Mac|iPod|iPhone|iPad/.test(navigator.platform) ? '⌘ K' : 'Ctrl K'
</script>
