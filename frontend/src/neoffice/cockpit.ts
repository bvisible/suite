// //// Neoffice — added file (no upstream equivalent): the Neoffice menu (NeoCockpit) around Drive, Meet, Calendar and
// //// the Suite's home.
// ////
// //// Upstream's unified shell (v0.1.0) draws a rail of icons and, beside it, the sidebar the area teleports in. Before
// //// that merge each of these apps mounted the Neoffice menu itself (shell/NeoCockpitBridge.vue): the module switcher,
// //// the search, Nora, the bell, and the app's own entries under them. Nothing mounts it any more, so Drive and Meet
// //// lost the menu and the Calendar was missing from the rail of whoever has no mailbox. This file keeps what the
// //// shell needs to bring it back: which areas the menu frames, what each one puts in it, and whether it is up.
// ////
// //// The menu is served by neoffice_theme (neocockpit.global.js). Mail, People and Admin keep upstream's rail. The home
// //// is the « Home » tab of the phone's bottom bar, reached from Drive and Meet: without the menu it was a page with no
// //// way to the ERP or the other apps (15.12). It lights the Drive's icon in the row of the apps: it is where documents
// //// are made and found, and an identity of its own would put one more icon, under a name nobody knows, in that row.
// //// A phone has the menu's bar above the page (menu button, search, bell; its menu ends with the row of the apps,
// //// as in every Neoffice app) and keeps upstream's bottom bar under it. When the menu cannot load, the rail and the
// //// area's own sidebar are drawn instead, as before.
import { getCurrentScope, onScopeDispose, ref, shallowReactive } from 'vue'

import { NEOFFICE_APP_ICONS } from '@/neoffice/appIcons'
import { openSettings } from '@/platform/settings'
import { translate as __ } from '@/platform/translation'

/** One entry of the menu's list. The menu draws a `color` swatch instead of an `icon` (calendars). */
export interface CockpitNavItem {
  label: string
  icon?: string
  route?: string
  onClick?: () => void
  active?: boolean
  badge?: string | number
  color?: string
  dim?: boolean
  shared?: boolean
  sharedTitle?: string
  readOnly?: boolean
  readOnlyTitle?: string
  onGear?: () => void
}

/** A titled group of the menu's list. With `onToggle` the title folds it (`collapsed`, kept by the area), `count` is what
 *  the title says at its right end, and `onGear` is one gear for the settings of all it lists. */
export interface CockpitNavSection {
  label?: string
  items: CockpitNavItem[]
  collapsed?: boolean
  onToggle?: () => void
  count?: string
  onGear?: () => void
  gearTitle?: string
}

/** The small block above the menu's fold toggle: Drive's storage. */
export interface CockpitFooter {
  label: string
  sub?: string
  percent?: number
  onClick?: () => void
}

export interface CockpitContext {
  nav: CockpitNavSection[]
  footer: CockpitFooter | null
}

/** How an area is named in the menu's module switcher (the menu knows Drive as `drive`, the shell as `files`). */
export interface CockpitApp {
  name: string
  title: string
  logo: string
}

const DRIVE: CockpitApp = { name: 'drive', title: 'Drive', logo: NEOFFICE_APP_ICONS.drive }

const COCKPIT_APPS = new Map<string, CockpitApp>([
  ['home', DRIVE],
  ['files', DRIVE],
  ['meet', { name: 'meet', title: 'Meet', logo: NEOFFICE_APP_ICONS.meet }],
  ['calendar', { name: 'calendar', title: 'Calendar', logo: NEOFFICE_APP_ICONS.calendar }],
])

/** The menu's identity for an area it frames, or null for an area that keeps upstream's rail. */
export function cockpitAppFor(area: string | undefined): CockpitApp | null {
  return (area && COCKPIT_APPS.get(area)) || null
}

/** Set once the menu could not load (no bundle, no boot, switched off): the rail comes back and stays. */
export const cockpitFailed = ref(false)

const EMPTY: CockpitContext = { nav: [], footer: null }
const sources = shallowReactive(new Map<string, () => CockpitContext>())

/** An area says what goes under the menu's switcher; the last to register for an area is the one read. */
export function registerCockpitContext(area: string, source: () => CockpitContext): () => void {
  sources.set(area, source)
  return () => {
    if (sources.get(area) === source) sources.delete(area)
  }
}

/** `registerCockpitContext` for a component or a composable: it is dropped with the scope that made it. */
export function useCockpitContext(area: string, source: () => CockpitContext): void {
  const stop = registerCockpitContext(area, source)
  if (getCurrentScope()) onScopeDispose(stop)
}

/** What the menu shows for `area`: what the area registered, nothing before it has. */
export function cockpitContextFor(area: string): CockpitContext {
  return sources.get(area)?.() ?? EMPTY
}

/** The row every framed area ends with. The rail's gear is not drawn beside the menu, and the settings (storage,
 *  calendar, the account) would otherwise have no way in from these areas. */
export function cockpitSettingsSection(): CockpitNavSection {
  return {
    items: [{ label: __('Settings'), icon: 'lucide-settings', onClick: () => openSettings() }],
  }
}
