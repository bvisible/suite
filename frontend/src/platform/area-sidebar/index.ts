export { default as AccountSwitcher } from './AccountSwitcher.vue'
export { accountSubmenu, accountUnreadLabel, type AccountUnread } from './accountSubmenu'
export { default as AreaSidebar } from './AreaSidebar.vue'
export { default as AreaSidebarFooter } from './AreaSidebarFooter.vue'
export { default as AreaSidebarTarget } from './AreaSidebarTarget.vue'
export {
  //// Neoffice — set by the shell while the Neoffice menu stands in place of the rail and the area's sidebar.
  areaSidebarFramed,
  OPEN_AREA_SIDEBAR_EVENT,
  hasAreaSidebar,
  openAreaSidebar,
  type OpenAreaSidebarDetail,
} from './state'
