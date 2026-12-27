import { until } from '@vueuse/core' //// Neoffice — no useStorage: see `calendars` below
import { defineStore } from 'pinia'
import { computed, reactive, ref, watch } from 'vue'

//// Neoffice — client, takeHiddenHere: see `calendars` below.
import { api, client, useQuery, type OutputOf } from '@/api'
import { calendarColor, calendarLabel, takeHiddenHere } from '@/apps/calendar/utils/calendars'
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
  //// mail sidebar and Meet read other lists. The contract lists the field (suite/calendar/http/routes.py).
  const calendarListParams = () =>
    accountId.value ? { account: accountId.value, erp_dates: 1 } : false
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
  //// Neoffice — whether the person has a mailbox of their own. A booking page takes its bookings on the calendar of that
  //// mailbox, and the server refuses it to anyone else (booking_page.py, _validate_hosts); upstream has no account without
  //// one. Whatever proposes a new booking page asks this first: the form was filled in, then refused.
  const hasMailbox = computed(
    () => !!userQuery.data?.accounts.some((account) => account.is_personal),
  )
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
  //// Neoffice — but there is one who organizes what is written there: `account`, whichever it is. Asked of a mail account
  //// only (the merge of v0.1.0), no event could be saved on a calendar kept in Neoffice.
  const participantIdentities = useQuery(api.mail.participantIdentities.list, account)
  const calendarQuery = useQuery(api.calendar.calendars.list, calendarListParams)
  //// Neoffice — each row as the server sends it, its switch included, a calendar of somebody else's or from outside too
  //// (suite/calendar/shown.py): upstream kept those in this browser.
  const calendarData = computed(() => calendarQuery.data)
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

  //// Neoffice — what this browser had hidden is told to the server, once (upstream: the same for its own older key).
  watch(
    () => calendarQuery.data,
    (rows) => {
      //// Neoffice — the keys are read and emptied once, the rows they named are hidden here at once.
      if (!rows) return
      const hidden = takeHiddenHere(localStorage)
      for (const row of rows) {
        if (!row.visible || !hidden.includes(row.name)) continue
        row.visible = 0
        void client
          .mutation(api.calendar.calendars.update, {
            account: row.account,
            id: row.id,
            visible: false,
          })
          .catch(() => {})
      }
    },
    { flush: 'sync', immediate: true },
  )

  //// Neoffice — how many times the dates of Neoffice changed on the server from this page (a list switched on, whose
  //// dates they are): the page asks for its entries again then, wherever it was changed (menu, settings).
  const datesChanged = ref(0)

  const calendarOptions = computed(() => {
    const accounts: UserAccount[] = userResource.data?.all_accounts ?? []
    return (
      (calendars.data ?? [])
        //// Neoffice — the dates of the ERP are no calendar of the mail server: not a place for an event, nor
        //// something to search in, to import into or to export (maintenance#1428).
        .filter((cal) => !isErpCalendar(cal))
        .map((cal) => ({
          label: calendarLabel(cal).label,
          description:
            cal.account === accountId.value
              ? undefined
              : //// Neoffice — the colleague who shares it, by name (suite/calendar/api, _calendar_rows).
                (cal.owner_name ?? accounts.find((a) => a.id === cal.account)?._name ?? undefined),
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

  //// Neoffice — who organizes a new event on a calendar kept in Neoffice (maintenance#1387): the account has no mail
  //// identity to send from, so upstream's rule (an identity both sendable and attendable) is empty there and no event
  //// could be saved. Its own participant identity organizes, and nothing is sent anyway.
  const organizerIdentity = computed<ParticipantIdentity | undefined>(() => {
    if (isLocal.value) {
      const own: ParticipantIdentity[] = participantIdentities.data ?? []
      return own.find((i) => i.default) ?? own[0]
    }
    const sendable = new Set<string>((identities.data ?? []).map((i: { email: string }) => i.email))
    const candidates: ParticipantIdentity[] = (participantIdentities.data ?? []).filter((i) =>
      sendable.has(i.email),
    )
    return candidates.find((i) => i.default) ?? candidates[0]
  })

  const ownEmails = computed(() =>
    [...(identities.data ?? []), ...(participantIdentities.data ?? [])].map(
      (identity) => identity.email,
    ),
  )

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
    //// Neoffice — see above.
    hasMailbox,
    preferredAccountId,
    resolveAccount,
    userResource,
    loadUser,
    loadForEventForm,
    identities,
    participantIdentities,
    calendars,
    //// Neoffice — see above.
    datesChanged,
    calendarOptions,
    accountCalendarOptions,
    organizerIdentity,
    ownEmails,
  }
})
