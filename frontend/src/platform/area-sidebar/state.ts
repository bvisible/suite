import { ref, type InjectionKey, type Ref } from 'vue'

import { isPhoneWidth } from '@/platform/phone-width'

export const OPEN_AREA_SIDEBAR_EVENT = 'suite:open-active-area-panel'

export interface OpenAreaSidebarDetail {
  area: string
}

export const AREA_SIDEBAR_TARGET_ID = 'suite-area-sidebar'

export const AREA_SIDEBAR_FOOTER_KEY: InjectionKey<Readonly<Ref<HTMLElement | null>>> =
  Symbol('area-sidebar-footer')

export const isPhone = isPhoneWidth

//// Neoffice — set by the shell while the Neoffice menu (neoffice/cockpit.ts) is drawn beside the content in place of
//// the rail and this sidebar: the area's entries are in the menu then, and the sidebar is not drawn (nor teleported
//// to a target that is not there).
export const areaSidebarFramed = ref(false)

const mounted = ref<Readonly<Record<string, number>>>({})

export function openAreaSidebar(area: string): void {
  window.dispatchEvent(
    new CustomEvent<OpenAreaSidebarDetail>(OPEN_AREA_SIDEBAR_EVENT, { detail: { area } }),
  )
}

export function hasAreaSidebar(area: string): boolean {
  return (mounted.value[area] ?? 0) > 0
}

export function trackAreaSidebar(area: string): () => void {
  mounted.value = { ...mounted.value, [area]: (mounted.value[area] ?? 0) + 1 }
  return () => {
    mounted.value = { ...mounted.value, [area]: Math.max(0, (mounted.value[area] ?? 0) - 1) }
  }
}
