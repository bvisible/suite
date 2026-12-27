import { defineAsyncComponent, defineComponent, h, type Component } from 'vue'
import { useRoute, type RouteMeta, type RouteRecordRaw } from 'vue-router'

import { loadBookingManagePage, loadBookingPage } from '@/apps/calendar'
import { RECOVERY_COPIES_TITLE } from '@/apps/drive'
import { areaDefinitions, findArea } from '@/composition/appRegistry'
import type { PhoneChromeOwner, ShellFrame } from '@/platform/contracts'
import AppLoadErrorView from '@/shell/AppLoadErrorView.vue'
import AreaFrameSkeleton from '@/shell/AreaFrameSkeleton.vue'

const RouteLoading = defineComponent({
  name: 'RouteLoading',
  setup: () => () => h('div', { class: 'h-full min-h-0 w-full min-w-0' }),
})

const AreaLoading = defineComponent({
  name: 'AreaLoading',
  setup() {
    const route = useRoute()
    return () => {
      const area = findArea(String(route.meta.area ?? ''))
      return area ? h(AreaFrameSkeleton, { area }) : h(RouteLoading)
    }
  },
})

function areaMeta(
  area: string,
  title: string,
  options: {
    frame?: ShellFrame
    scroll?: 'shell' | 'content'
    phoneChrome?: PhoneChromeOwner
    allowGuest?: boolean
  } = {},
): RouteMeta {
  return {
    area,
    frame: options.frame ?? 'shell',
    scroll: options.scroll ?? 'shell',
    phoneChrome: options.phoneChrome,
    allowGuest: options.allowGuest,
    title,
  }
}

function phoneHomeAt(target: unknown) {
  if (typeof target !== 'string') return undefined
  const path = target.split(/[?#]/)[0]
  const area = areaDefinitions.find(
    ({ phoneNav, to }) => phoneNav && (path === to || path.startsWith(`${to}/`)),
  )
  return area?.to
}

function placeholder(path: string, name: string, meta: RouteMeta): RouteRecordRaw {
  return { path, name, component: AreaLoading, meta }
}

export const canonicalRoutes: RouteRecordRaw[] = [
  placeholder(
    '/admin/:pathMatch(.*)*',
    'area-placeholder-admin',
    areaMeta('admin', 'Admin', { scroll: 'content' }),
  ),
  //// Neoffice — Suite's home is /suite/home (see router/index.ts): /home is the reader's own home, the desk.
  placeholder('/suite/home', 'area-placeholder-home', areaMeta('home', 'Home')),
  placeholder('/drive', 'area-placeholder-files-root', areaMeta('files', 'My files')),
  placeholder(
    '/drive/organization',
    'area-placeholder-files-organization',
    areaMeta('files', 'Organization files'),
  ),
  placeholder(
    '/drive/f/:node/:slug?',
    'area-placeholder-files-folder',
    areaMeta('files', 'Folder', { allowGuest: true }),
  ),
  placeholder('/drive/recent', 'area-placeholder-files-recent', areaMeta('files', 'Recent')),
  placeholder('/drive/starred', 'area-placeholder-files-starred', areaMeta('files', 'Starred')),
  placeholder(
    '/drive/shared-with-me',
    'area-placeholder-files-shared-with-me',
    areaMeta('files', 'Shared with me'),
  ),
  placeholder('/drive/trash', 'area-placeholder-files-trash', areaMeta('files', 'Trash')),
  placeholder(
    '/drive/recovery',
    'area-placeholder-files-recovery',
    areaMeta('files', RECOVERY_COPIES_TITLE),
  ),
  placeholder(
    '/mail/:pathMatch(.*)*',
    'area-placeholder-mail',
    areaMeta('mail', 'Mail', {
      scroll: 'content',
      phoneChrome: 'page',
    }),
  ),
  placeholder(
    '/calendar/:pathMatch(.*)*',
    'area-placeholder-calendar',
    areaMeta('calendar', 'Calendar', { scroll: 'content' }),
  ),
  placeholder(
    '/contacts/:pathMatch(.*)*',
    'area-placeholder-people',
    areaMeta('people', 'Contacts', { scroll: 'content' }),
  ),
  placeholder(
    '/meet/:pathMatch(.*)*',
    'area-placeholder-meet',
    areaMeta('meet', 'Meet', { scroll: 'content' }),
  ),
  {
    path: '/d/:node',
    component: defineAsyncRoute(() => import('@/composition/DocumentHost.vue')),
    meta: areaMeta('files', 'Opening…', {
      scroll: 'content',
      allowGuest: true,
    }),
    children: [
      { path: 'present', name: 'slides-slideshow', component: RouteLoading },
      { path: ':slug?', name: 'document-host', component: RouteLoading },
    ],
  },
]

export const routes: RouteRecordRaw[] = [
  ...canonicalRoutes,
  {
    path: '/notifications',
    name: 'notifications',
    component: () => import('@/composition/notifications/NotificationsPage.vue'),
    meta: { frame: 'shell', scroll: 'content', title: 'Notifications' },
  },
  {
    path: '/join/:requestKey?',
    name: 'suite-join',
    component: () => import('@/composition/onboarding/JoinView.vue'),
    props: true,
    meta: {
      frame: 'none',
      scroll: 'content',
      allowGuest: true,
      //// Neoffice — Neoffice's name in the tab, not upstream's « Frappe Suite » (#1316).
      title: 'Join Neoffice',
      onboarding: true,
    },
  },
  {
    path: '/book/:slug',
    name: 'calendar-booking-page',
    component: loadBookingPage,
    props: true,
    meta: { frame: 'none', scroll: 'content', allowGuest: true, title: 'Book a time' },
  },
  {
    path: '/book/:slug/:token',
    name: 'calendar-booking-manage',
    component: loadBookingManagePage,
    props: (route) => ({
      slug: route.params.slug,
      token: route.params.token,
      action: typeof route.query.do === 'string' ? route.query.do : undefined,
    }),
    meta: { frame: 'none', scroll: 'content', allowGuest: true, title: 'Your booking' },
  },
  {
    //// Neoffice — upstream: Suite's own sign-in page. The site has one already (Frappe's, with the site's look, its
    //// language and the portal's accounts), so a move to `/login` inside the app leaves it for that page, whole.
    //// Remove with refuse_suites_own_sign_in (suite/suite_core/neoffice.py), when Suite's page becomes the site's.
    path: '/login',
    name: 'suite-login',
    component: RouteLoading,
    beforeEnter: (to) => {
      window.location.replace(to.fullPath)
      return false
    },
    meta: {
      frame: 'none',
      scroll: 'content',
      allowGuest: true,
      title: 'Sign in',
    },
  },
  {
    path: '/suite/security-setup',
    name: 'suite-security-setup',
    component: () => import('@/composition/auth/SecuritySetupView.vue'),
    meta: {
      frame: 'none',
      scroll: 'content',
      title: 'Secure your account',
      onboarding: true,
    },
  },
  {
    path: '/suite/welcome',
    name: 'suite-welcome',
    component: () => import('@/composition/onboarding/JoinView.vue'),
    //// Neoffice — Neoffice's name in the tab, not upstream's « Frappe Suite » (#1316).
    meta: { frame: 'none', scroll: 'content', title: 'Welcome to Neoffice', onboarding: true },
  },
  {
    path: '/people/:pathMatch(.*)*',
    redirect: (to) => to.fullPath.replace(/^\/people/i, '/contacts'),
  },
  {
    path: '/draw',
    //// Neoffice — Suite's home is /suite/home, not /home (frontend/src/router/index.ts).
    redirect: '/suite/home',
    meta: areaMeta('home', 'Home'),
  },
  {
    path: '/draw/editor',
    //// Neoffice — Suite's home is /suite/home, not /home (frontend/src/router/index.ts).
    redirect: (to) =>
      typeof to.query.drawing === 'string' && to.query.drawing
        ? { name: 'document-host', params: { node: to.query.drawing } }
        : '/suite/home', //// Neoffice — Suite's home, not /home (see the marker above).
    meta: areaMeta('files', 'Opening…', { scroll: 'content' }),
  },
  {
    path: '/suite/setup',
    name: 'suite-setup',
    component: () => import('@/composition/onboarding/SetupView.vue'),
    meta: {
      frame: 'none',
      scroll: 'content',
      //// Neoffice — Neoffice's name in the tab, not upstream's « Frappe Suite » (#1316).
      title: 'Set up Neoffice',
      onboarding: true,
    },
  },
  {
    path: '/suite/load-error',
    name: 'app-load-error',
    component: AppLoadErrorView,
    props: (to) => ({ phoneHome: phoneHomeAt(to.query.redirect) }),
    //// Neoffice — Neoffice's name in the tab, not upstream's « Frappe Suite » (#1316).
    meta: { frame: 'none', scroll: 'content', allowGuest: true, title: 'Neoffice' },
  },
  {
    path: '/:pathMatch(.*)*',
    name: 'not-found',
    component: () => import('@/shell/NotFoundView.vue'),
    props: (to) => ({ phoneHome: phoneHomeAt(to.path) }),
    meta: {
      frame: 'none',
      scroll: 'content',
      //// Neoffice — Neoffice's name in the tab, not upstream's « Frappe Suite » (#1316).
      title: 'Neoffice',
    },
  },
]

export function areaPlaceholderNames(areaId: string): string[] {
  return canonicalRoutes
    .flatMap((route) => {
      const mappedValue = {
        name: String(route.name ?? ''),
        area: route.meta?.area,
      }
      return mappedValue.area === areaId && mappedValue.name.startsWith('area-placeholder-')
        ? [mappedValue]
        : []
    })
    .map((route) => route.name)
}

function defineAsyncRoute(loader: () => Promise<{ default: Component }>): Component {
  const AsyncComponent = defineAsyncComponent(loader)
  return defineComponent({
    name: 'AsyncRoute',
    setup: () => () => h(AsyncComponent),
  })
}
