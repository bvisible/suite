import { frappeRequest } from 'frappe-ui' //// Neoffice — on-demand mailbox provisioning in the guard below
import { onBeforeRouteUpdate, type RouteLocationNormalized } from 'vue-router'

import { userStore } from '@/apps/calendar/stores/user'
import { lastCalendarView } from '@/apps/calendar/utils/lastView'
import { useScreenSize } from '@/composables/useScreenSize'

type Params = Record<string, string | string[]>

const resolveShortcut = (
  name: string | symbol | null | undefined,
  params: Params,
  accountId: string,
) => {
  const { isMobile } = useScreenSize()
  const defaultRoute = {
    name: lastCalendarView() ?? (isMobile.value ? 'calendar-agenda' : 'calendar-month'),
    params: { accountId },
  }

  switch (name) {
    case 'calendar-date-shortcut':
      return { ...defaultRoute, params: { ...params, accountId } }
    case 'calendar-month-shortcut':
      return { name: 'calendar-month', params: { accountId, ...params } }
    case 'calendar-week-shortcut':
      return { name: 'calendar-week', params: { accountId, ...params } }
    case 'calendar-day-shortcut':
      return { name: 'calendar-day', params: { accountId, ...params } }
    case 'calendar-agenda-shortcut':
      return { name: 'calendar-agenda', params: { accountId, ...params } }
    case 'calendar-search-shortcut':
      return { name: 'calendar-search', params: { accountId } }
    default:
      return defaultRoute
  }
}

export const calendarGuard = async (to: RouteLocationNormalized) => {
  if (typeof to.name !== 'string' || !to.name.startsWith('calendar-')) return

  const store = userStore()
  await store.loadUser()
  const user = store.userResource.data

  //// Neoffice — the calendar kept in Neoffice for a desk user without a mailbox (maintenance#1387) arrives apart
  //// from the mail accounts.
  const localCalendarAccount = (data: unknown) =>
    (data as { local_calendar_account?: string | null } | undefined)?.local_calendar_account
  store.resolveAccount(
    user?.accounts,
    typeof to.params.accountId === 'string' ? to.params.accountId : undefined,
    //// Neoffice — the calendar kept in Neoffice, apart from the mail accounts (maintenance#1387).
    localCalendarAccount(user),
  )
  const accountId = store.accountId

  // //// Neoffice: a desk user must ALWAYS have a calendar. If they arrive
  //// without a JMAP account, provision their mailbox on demand (covers the
  //// brief async window after signup / a missed backfill) BEFORE falling
  //// back to the informational page. Website (client) users get no mailbox
  //// and land on calendar-no-account. Guard against a re-entry loop by only
  //// trying when we're not already on the no-account page. ////
  if (!accountId) {
    if (to.name !== 'calendar-no-account') {
      try {
        const ok = await frappeRequest({
          url: 'suite.mail.events.ensure_personal_mail_account',
        })
        if (ok) {
          await store.loadUser()
          store.resolveAccount(
            store.userResource.data?.accounts,
            to.params.accountId as string | undefined,
            localCalendarAccount(store.userResource.data),
          )
          if (store.accountId) {
            //// Neoffice — the query rides along here too: it carries the open event's deep link (?event=).
            return to.meta.shortcut
              ? {
                  ...resolveShortcut(to.name, to.params, store.accountId),
                  query: to.query,
                }
              : undefined
          }
        }
      } catch (e) {
        //// fall through to the informational page
      }
      //// Neoffice — still no mailbox (none can be made here, or making it failed): the calendar kept in
      //// Neoffice rather than the dead end (maintenance#1387). A portal user gets none and stays below.
      try {
        const local = (await frappeRequest({
          url: 'suite.calendar.local.ensure_local_calendar_account',
        })) as string | null
        if (local) {
          store.resolveAccount([], undefined, local)
          if (store.accountId) {
            return to.meta.shortcut
              ? {
                  ...resolveShortcut(to.name, to.params, store.accountId),
                  query: to.query,
                }
              : { name: 'calendar-month', params: { accountId: store.accountId } }
          }
        }
      } catch (e) {
        //// the informational page
      }
      return { name: 'calendar-no-account' }
    }
    return undefined //// already on no-account, stay
  }

  //// Neoffice — whoever has a calendar does not stay on the no-account page (a bookmark, a reload).
  if (to.name === 'calendar-no-account') return { name: 'calendar-month', params: { accountId } }

  if (to.meta.shortcut)
    return { ...resolveShortcut(to.name, to.params, accountId), query: to.query }
}

export const followRouteAccount = () =>
  onBeforeRouteUpdate((to, from) =>
    to.params.accountId === from.params.accountId ? true : calendarGuard(to),
  )
