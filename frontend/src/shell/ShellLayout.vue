<template>
  <GuestSurface v-if="showGuestSurface" :scroll="scrollOwner">
    <slot />
    <template v-if="guestProgressSlot" #uploads>
      <Button
        v-if="guestProgress"
        variant="ghost"
        :label="__('Uploads')"
        :tooltip="progressDetail(guestProgress)"
        @click="openGuestProgress"
      >
        <template #icon>
          <span class="relative grid size-4 place-items-center">
            <span class="lucide-upload size-4" aria-hidden="true" />
            <AreaProgressDot :progress="guestProgress" :label="__('Uploads')" />
          </span>
        </template>
      </Button>
    </template>
  </GuestSurface>

  <template v-else-if="resolvedFrame === 'shell'">
    <DesktopShell
      v-if="!isMobile"
      :scroll="scrollOwner === 'shell'"
      class="h-full suite-area-shell"
    >
      <!-- //// Neoffice — on Drive, Meet, Calendar and the Suite's home the Neoffice menu stands where the rail and the area's sidebar
           stood: it carries the modules, the search, Nora and the area's own entries (neoffice/cockpit.ts). Mail,
           People and Admin keep upstream's rail; so does an area whose menu could not load. A phone has the
           menu's bar too (below). //// -->
      <template v-if="cockpitShown && cockpitAreaId" #rail>
        <CockpitFrame :area="cockpitAreaId" />
      </template>
      <template v-else-if="railShown" #rail>
        <Rail
          :areas="areas"
          :active-area="activeArea?.id"
          :badges="badges"
          :preload-area="preloadArea"
        >
          <template #bell><slot name="bell" /></template>
        </Rail>
      </template>
      <!-- //// Neoffice — no sidebar slot while the menu frames the area: the menu is the sidebar. //// -->
      <template v-if="!cockpitShown" #sidebar>
        <AreaSidebarTarget />
      </template>
      <ContentPane :scroll="scrollOwner">
        <UnavailableSurface
          v-if="unavailable"
          :title="unavailable.title"
          :reason="unavailable.reason"
          :next-step="unavailable.nextStep"
        />
        <slot v-else />
      </ContentPane>
    </DesktopShell>

    <!-- //// Neoffice — on a phone too, Drive, Meet, Calendar and the Suite's home carry the Neoffice menu: its bar (menu button, search,
         bell) stands above the page, and its menu ends with the row of the apps (the ERP, NeoMail, Calendar, Drive,
         Meet…) as in every other Neoffice app. Upstream's phone shell had no way out of these areas but its own bottom
         bar (osiris, 15.12). The bottom bar stays under the page. Without the menu (Mail, People, Admin, an area
         it could not load for) the wrapper is no box at all and the shell is upstream's. //// -->
    <div v-else :class="cockpitShown ? 'suite-phone-cockpit' : 'contents'">
      <CockpitFrame v-if="cockpitShown && cockpitAreaId" :area="cockpitAreaId" />
      <div :class="cockpitShown ? 'suite-phone-cockpit-body' : 'contents'">
        <MobileShell class="h-full" :class="{ 'suite-page-phone-chrome': pageOwnsPhoneChrome }">
          <ContentPane :scroll="scrollOwner">
            <UnavailableSurface
              v-if="unavailable"
              :title="unavailable.title"
              :reason="unavailable.reason"
              :next-step="unavailable.nextStep"
            />
            <slot v-else />
          </ContentPane>
          <AccountSheet
            v-model:open="accountSheetOpen"
            :areas="accountSheetAreas(areas)"
            :active-area="activeNavArea"
            :badges="badges"
          />
          <!-- //// Neoffice — upstream's phone shell, one level deeper: see above. -->
          <template v-if="!pageOwnsPhoneChrome && !shellPhoneNavHidden" #nav>
            <div ref="phoneNav">
              <component
                :is="activeArea.phoneNav"
                v-if="activeArea?.phoneNav && activeArea.id === route.meta.area && !unavailable"
              />
              <MobileNav
                v-else
                :areas="areas"
                :active-area="activeArea?.id"
                @open-account="accountSheetOpen = true"
              >
                <template #bell-tab><slot name="bell-tab" /></template>
              </MobileNav>
            </div>
          </template>
        </MobileShell>
      </div>
    </div>
  </template>

  <slot v-else-if="resolvedFrame === 'none'" />

  <SuiteSettingsDialog
    v-if="showsAccountTools"
    v-model:open="showSettings"
    v-model:tab="settingsTab"
  />
  <SuiteCommandPalette v-if="showsAccountTools" :areas="areas" />
  <ShortcutsDialog v-model:open="shellShortcutsOpen" />
</template>

<script setup lang="ts">
import { useResizeObserver } from '@vueuse/core'
import { Button, DesktopShell, MobileShell } from 'frappe-ui'
import { computed, defineAsyncComponent, onUnmounted, ref, useTemplateRef, watch } from 'vue'
import { useRoute } from 'vue-router'

import { cockpitAppFor, cockpitFailed } from '@/neoffice/cockpit'
//// Neoffice — the Neoffice menu around Drive, Meet and Calendar (neoffice/cockpit.ts).
import CockpitFrame from '@/neoffice/CockpitFrame.vue'
//// Neoffice — an address opens a page of the settings (?settings=).
import { useSettingsLink } from '@/neoffice/settingsLink'
import { areaSidebarFramed, AreaSidebarTarget } from '@/platform/area-sidebar'
import {
  owningAreaId,
  type AreaBadge,
  type AreaDefinition,
  type ScrollOwner,
  type ShellFrame,
} from '@/platform/contracts'
import { shellPhoneChromeRequested, shellPhoneNavHidden } from '@/platform/phone-chrome'
import { railHidden } from '@/platform/rail'
import { missingCapabilities, useSession } from '@/platform/session'
import { shellShortcutsOpen, ShortcutsDialog, useShortcutsKey } from '@/platform/shortcuts'
import { translate as __ } from '@/platform/translation'
import { accountSheetAreas } from '@/shell/accountMenu'
import AccountSheet from '@/shell/AccountSheet.vue'
import { progressDetail, useAreaProgress } from '@/shell/areaProgress'
import AreaProgressDot from '@/shell/AreaProgressDot.vue'
import ContentPane from '@/shell/ContentPane.vue'
import GuestSurface from '@/shell/GuestSurface.vue'
import MobileNav from '@/shell/MobileNav.vue'
import Rail from '@/shell/Rail.vue'
import { useReturnToSecurity } from '@/shell/settings/useReturnToSecurity'
import { settingsTab, showSettings } from '@/shell/settings/useSettingsDialog'
import { useTwoFactorReminder } from '@/shell/twoFactorReminder'
import { describeUnavailable } from '@/shell/unavailable'
import UnavailableSurface from '@/shell/UnavailableSurface.vue'
import { isMobile } from '@/shell/useIsMobile'

const props = defineProps<{
  areas: readonly AreaDefinition[]
  activeArea?: AreaDefinition
  badges: Readonly<Record<string, AreaBadge | undefined>>
  preloadArea?: (area: AreaDefinition) => void
}>()

defineSlots<{
  default?: () => unknown
  bell?: () => unknown
  'bell-tab'?: () => unknown
}>()

const route = useRoute()
//// Neoffice — see the import.
useSettingsLink()
const SuiteSettingsDialog = defineAsyncComponent(
  () => import('@/shell/settings/SuiteSettingsDialog.vue'),
)
const SuiteCommandPalette = defineAsyncComponent(() => import('@/shell/SuiteCommandPalette.vue'))
const session = useSession()
const showsAccountTools = computed(
  () =>
    session.status.value === 'authenticated' && !route.meta.onboarding && route.path !== '/login',
)
useReturnToSecurity(showsAccountTools)
const activeArea = computed(() => props.activeArea)
const activeNavArea = computed(() => owningAreaId(props.areas, activeArea.value?.id))
const railShown = computed(() => !railHidden.value)
useShortcutsKey()
const unavailable = computed(() => {
  const area = activeArea.value
  if (!area || session.status.value !== 'authenticated') return null
  if (route.meta.allowGuest === true) return null
  const missing = missingCapabilities(area.requires, session)
  return missing.length
    ? describeUnavailable(area.label(), missing, !!session.user.value?.is_mail_server_configured)
    : null
})
//// Neoffice — the menu frames the area, on a desktop and on a phone, when the rail would be there (a document opened
//// full screen hides it), the area is available, and the menu has not failed to load.
const cockpitAreaId = computed(() =>
  cockpitAppFor(activeArea.value?.id) ? activeArea.value?.id : undefined,
)
const cockpitShown = computed(
  () =>
    !!cockpitAreaId.value &&
    railShown.value &&
    !unavailable.value &&
    !cockpitFailed.value &&
    session.status.value === 'authenticated',
)
watch(cockpitShown, (shown) => (areaSidebarFramed.value = shown), { immediate: true })
onUnmounted(() => (areaSidebarFramed.value = false))
const showGuestSurface = computed(
  () =>
    session.status.value === 'guest' &&
    route.meta.allowGuest === true &&
    route.meta.frame !== 'none' &&
    typeof route.meta.area === 'string',
)
const areaProgress = useAreaProgress()
const guestProgressSlot = computed(() => showGuestSurface.value && route.meta.scroll !== 'content')
const guestProgress = computed(() => {
  const area = route.meta.area
  if (!guestProgressSlot.value || !area) return null
  return areaProgress?.progress(area) ?? null
})
function openGuestProgress() {
  const area = route.meta.area
  if (area) areaProgress?.open(area)
}
const resolvedFrame = computed<ShellFrame | null>(() => {
  if (showGuestSurface.value) return null
  if (unavailable.value) return 'shell'
  if (session.status.value === 'guest' && route.meta.allowGuest !== true) return null
  return route.meta.frame ?? 'none'
})
useTwoFactorReminder(() => resolvedFrame.value === 'shell')
const scrollOwner = computed<ScrollOwner>(() =>
  route.meta.scroll === 'content' ? 'content' : 'shell',
)
const phoneNav = useTemplateRef<HTMLElement>('phoneNav')
const setPhoneNavHeight = (height: number | null) =>
  height === null
    ? document.documentElement.style.removeProperty('--suite-phone-nav-height')
    : document.documentElement.style.setProperty('--suite-phone-nav-height', `${height}px`)
useResizeObserver(phoneNav, ([entry]) => {
  const checkedEventTarget = entry.target
  if (!(checkedEventTarget instanceof HTMLElement)) return
  return setPhoneNavHeight(entry ? checkedEventTarget.offsetHeight : null)
})
watch(phoneNav, (element) => {
  if (!element) setPhoneNavHeight(null)
})
onUnmounted(() => setPhoneNavHeight(null))

const pageOwnsPhoneChrome = computed(
  () =>
    route.meta.phoneChrome === 'page' &&
    unavailable.value === null &&
    !shellPhoneChromeRequested.value,
)

const accountSheetOpen = ref(false)
watch([() => route.fullPath, isMobile], () => {
  accountSheetOpen.value = false
})
</script>

<style scoped>
/* //// Neoffice — a phone with the Neoffice menu: the menu's bar (52 px, in the flow) above, the phone shell below it.
   //// The phone shell is `fixed inset-0`: placed in the body of the column it fills that box, not the screen.
   //// An installed app: the bar clears the notch, and the shell's own padding for it is not wanted twice. */
.suite-phone-cockpit {
  position: fixed;
  inset: 0;
  display: flex;
  flex-direction: column;
}
.suite-phone-cockpit-body {
  position: relative;
  flex: 1 1 0;
  min-height: 0;
}
.suite-phone-cockpit-body :deep([data-slot='mobile-shell']) {
  position: absolute;
}
@media (display-mode: standalone) {
  .suite-phone-cockpit {
    padding-top: env(safe-area-inset-top);
  }
  .suite-phone-cockpit-body :deep([data-slot='mobile-shell'] > :first-child) {
    padding-top: 0;
  }
}

.suite-page-phone-chrome > :deep(div:first-child) {
  padding-top: 0;
}

.suite-area-shell
  :deep(
    [data-slot='desktop-shell-content']
      > [data-slot='scroll-area']
      > [data-slot='scroll-area-viewport']
      > div
  ) {
  display: flex;
  min-height: 100%;
  flex-direction: column;
}
</style>
