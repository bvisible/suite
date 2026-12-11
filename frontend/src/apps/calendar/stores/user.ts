import { until, useStorage } from '@vueuse/core'
import { defineStore } from 'pinia'
import { computed, reactive, ref, watch } from 'vue'

import { api, useQuery, type OutputOf } from '@/api'
import {
  calendarColor,
  carriedVisibility,
  type SharedVisibility,
} from '@/apps/calendar/utils/calendars'
//// Neoffice — the dates of the ERP come in the list of calendars as calendars of their own (maintenance#1428).
import { isErpCalendar } from '@/apps/calendar/utils/erpDates'
import { useSession } from '@/platform/session'

type UserAccount = NonNullable<OutputOf<typeof api.mail.account.get>>['accounts'][number]
type ParticipantIdentity = OutputOf<typeof api.mail.participantIdentities.list>[number]
const ACCOUNT_STORAGE_KEY = 'mail-account-id'
const FORM_LOAD_WAIT_MS = 10_000
export const userStore = defineStore('calendar-user', () => {
  const accountId = ref('')
  //// Neoffice — the account of the calendar kept in Neoffice for a desk user without a mailbox
  //// (maintenance#1387, suite/calendar/local.py), and whether it is the one open: what needs a mail
  //// account (sharing, CalDAV, invitations, writing to the participants) then stays hidden.
  const localAccountId = ref('')
  const isLocal = computed(() => !!accountId.value && accountId.value === localAccountId.value)
  const preferredAccountId = () => localStorage.getItem(ACCOUNT_STORAGE_KEY)
  const resolveAccount = (
    accounts?: readonly UserAccount[],
    routeAccountId?: string,
    //// Neoffice — the calendar kept in Neoffice arrives apart from the mail accounts (maintenance#1387).
    localAccount?: string | null,
  ) => {
    //// Neoffice — no mail account: the calendar kept in Neoffice, never remembered under the mail app's key.
    if (!accounts?.length) {
      if (localAccount) {
        localAccountId.value = localAccount
        if (accountId.value !== localAccount) setAccount(localAccount, false)
      }
      return
    }

    if (routeAccountId && accounts.some((a) => a.id === routeAccountId)) {
      if (routeAccountId !== accountId.value) setAccount(routeAccountId)
      return
    }

    const localId = preferredAccountId()
    if (localId && accounts.some((a) => a.id === localId)) {
      if (localId !== accountId.value) setAccount(localId)
      return
    }

    if (accountId.value) return
    const personalId = accounts.find((a) => a.is_personal)?.id
    if (personalId) setAccount(personalId)
  }
  //// Neoffice — `remember`: a local calendar account is not a mailbox, and the mail app shares this key.
  const setAccount = (id: string, remember = true) => {
    accountId.value = id
    if (remember) localStorage.setItem(ACCOUNT_STORAGE_KEY, id)
  }
  const account = () =>
    accountId.value
      ? {
          account: accountId.value,
        }
      : false
  //// Neoffice — `erp_dates`: the dates of the ERP (tasks, leaves, bookings...) follow the person's own calendars, as
  //// read-only calendars of their own (maintenance#1428, suite/calendar/sources.py). Only the calendar app asks: the
  //// mail sidebar and Meet read other lists. Typed loosely: the generated API input lists no such field.
  const calendarListParams = () =>
    accountId.value ? ({ account: accountId.value, erp_dates: 1 } as { account: string }) : false
  const mailAccount = () =>
    accountId.value && !isLocal.value ? { account: accountId.value } : false
  const userQuery = useQuery(api.mail.account.get, () => (useSession().user.value ? {} : false))
  const userData = computed(() => {
    const data = userQuery.data
    return data
      ? {
          ...data,
          all_accounts: data.accounts,
          accounts: data.accounts.filter((account) => account.in_calendar),
        }
      : data
  })
  const userResource = reactive({
    get data() {
      return userData.value
    },
    refetch: userQuery.refetch,
  })
  const loadUser = () => userQuery.refetch()
  //// Neoffice — with the local calendar account (maintenance#1387), which the account call answers beside the mail ones.
  const localCalendarAccount = () =>
    (userQuery.data as { local_calendar_account?: string | null } | undefined)
      ?.local_calendar_account
  watch(
    //// Neoffice — the calendar kept in Neoffice follows the mail accounts (maintenance#1387).
    () => [userData.value?.accounts, localCalendarAccount()] as const,
    ([accounts, localAccount]) => resolveAccount(accounts, undefined, localAccount),
    {
      flush: 'sync',
    },
  )
  watch(
    () => userQuery.error,
    (error) => {
      if (error && 'type' in error && error.type === 'AuthenticationError')
        window.location.replace('/login?redirect-to=/calendar')
    },
  )
  //// Neoffice — no mail identity to list on a calendar kept in Neoffice: `mailAccount` is false there (maintenance#1387).
  const identities = useQuery(api.mail.identities.list, mailAccount)
  const participantIdentities = useQuery(api.mail.participantIdentities.list, mailAccount)
  const calendarQuery = useQuery(api.calendar.calendars.list, calendarListParams)
  const calendarData = computed(() =>
    calendarQuery.data?.map((cal) =>
      //// Neoffice — a source of the ERP's dates keeps what the server says: its switch is kept by the app that provides
      //// it, and the entries of a source that is off are not sent (maintenance#1428). The visibility kept in this
      //// browser is for a calendar shared read-only.
      cal.may_write_all || isErpCalendar(cal)
        ? cal
        : {
            ...cal,
            visible: sharedVisibility.value[cal.name] ?? 0,
          },
    ),
  )
  const calendars = reactive({
    get data() {
      return calendarData.value
    },
    refetch: calendarQuery.refetch,
    get isFetching() {
      return calendarQuery.isFetching
    },
    get error() {
      return calendarQuery.error
    },
  })

  const sharedVisibility = useStorage<SharedVisibility>('calendar-shared-visibility', {})

  const LEGACY_HIDDEN_KEY = 'calendar-hidden-shared'
  watch(
    () => calendarQuery.data,
    (rows) => {
      const legacy = localStorage.getItem(LEGACY_HIDDEN_KEY)
      if (!rows || legacy === null) return
      try {
        sharedVisibility.value = carriedVisibility(rows, JSON.parse(legacy), sharedVisibility.value)
      } catch {}
      localStorage.removeItem(LEGACY_HIDDEN_KEY)
    },
    { flush: 'sync', immediate: true },
  )

  const calendarOptions = computed(() => {
    const accounts: UserAccount[] = userResource.data?.all_accounts ?? []
    return (
      (calendars.data ?? [])
        //// Neoffice — the dates of the ERP are no calendar of the mail server: not a place for an event, nor
        //// something to search in, to import into or to export (maintenance#1428).
        .filter((cal) => !isErpCalendar(cal))
        .map((cal) => ({
          label: cal._name,
          description:
            cal.account === accountId.value
              ? undefined
              : (accounts.find((a) => a.id === cal.account)?._name ?? undefined),
          value: cal.name,
          account: cal.account,
          color: calendarColor(calendars.data, cal.name),
          writable: !!cal.may_write_all,
        }))
    )
  })

  const accountCalendarOptions = (account: string) =>
    calendarOptions.value
      .filter((option) => option.account === account)
      .map((option) => ({
        ...option,
        value: option.value.split('|')[1],
      }))

  const organizerIdentity = computed<ParticipantIdentity | undefined>(() => {
    const sendable = new Set<string>((identities.data ?? []).map((i: { email: string }) => i.email))
    const candidates: ParticipantIdentity[] = (participantIdentities.data ?? []).filter((i) =>
      sendable.has(i.email),
    )
    return candidates.find((i) => i.default) ?? candidates[0]
  })

  const loadForEventForm = async () => {
    if (userQuery.data === undefined) await loadUser().catch(() => undefined)
    //// Neoffice — with the calendar kept in Neoffice (maintenance#1387).
    resolveAccount(userData.value?.accounts, undefined, localCalendarAccount())
    if (!accountId.value) return
    await Promise.all(
      [identities, participantIdentities, calendarQuery].map((query) =>
        until(() => query.status).not.toBe('pending', { timeout: FORM_LOAD_WAIT_MS }),
      ),
    )
  }
  return {
    accountId,
    //// Neoffice — isLocal added (maintenance#1387).
    isLocal,
    preferredAccountId,
    resolveAccount,
    userResource,
    loadUser,
    loadForEventForm,
    identities,
    participantIdentities,
    calendars,
    sharedVisibility,
    calendarOptions,
    accountCalendarOptions,
    organizerIdentity,
  }
})
