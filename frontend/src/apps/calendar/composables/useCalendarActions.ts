//// Neoffice — Users: a calendar is shared from here, upstream has no sharing screen.
//// RefreshCw: one from outside is read again from here.
import { Eye, EyeOff, Pencil, Pin, RefreshCw, Trash2, Users } from 'lucide-vue-next'
import { ref } from 'vue'

import { api, client } from '@/api'
//// Neoffice — see readAgain.
import { reasonOf, useOutsideCalendars } from '@/apps/calendar/composables/useOutsideCalendars'
import { userStore } from '@/apps/calendar/stores/user'
import { raiseToast } from '@/apps/calendar/utils'
import { isDeletableCalendar, type CalendarRow } from '@/apps/calendar/utils/calendars'
//// Neoffice — see toggleVisible.
import { isErpCalendar } from '@/apps/calendar/utils/erpDates'
import { translate as __ } from '@/platform/translation'

export const useCalendarActions = () => {
  const store = userStore()
  const outside = useOutsideCalendars() //// Neoffice — see readAgain.

  const selected = ref<CalendarRow>()
  const showEdit = ref(false)
  const showDelete = ref(false)
  const showShare = ref(false) //// Neoffice — see `share`.

  const makeDefault = async (calendar: CalendarRow) => {
    await client.mutation(api.calendar.calendars.update, {
      account: calendar.account,
      id: calendar.id,
      default: true,
    })
    raiseToast(__('Default calendar changed'))
  }

  //// Neoffice — one switch for every row of the list, a calendar of somebody else's and the dates of Neoffice included:
  //// the server knows where each is kept (suite/calendar/api, edit_calendar). Upstream kept those in this browser.
  const toggleVisible = async (calendar: CalendarRow) => {
    const visible = calendar.visible ? 0 : 1
    calendar.visible = visible
    //// Neoffice — awaited: what follows needs the server to have the switch.
    try {
      await client.mutation(api.calendar.calendars.update, {
        account: calendar.account,
        id: calendar.id,
        visible: !!visible,
      })
      //// Neoffice — a list of dates that is off sends no entry: shown again, they are asked for.
      if (visible && isErpCalendar(calendar)) store.datesChanged += 1
    } catch {
      calendar.visible = visible ? 0 : 1
    }
  }

  //// Neoffice — something was just written in this calendar: hidden, it is shown again. The page said « created » and the
  //// event appeared nowhere.
  const showWritten = async (name?: string) => {
    const calendar = store.calendars.data?.find((row) => row.name === name)
    if (calendar && !calendar.visible) await toggleVisible(calendar)
  }

  const create = () => edit(undefined)

  const edit = (calendar?: CalendarRow) => {
    selected.value = calendar
    showEdit.value = true
  }

  //// Neoffice — a colleague's calendar one may modify is written in, not renamed or recoloured: that is its owner's
  //// (suite/calendar/guest.py). One of a team's account, reached by the account switcher, stays editable. One the person
  //// follows at Google, Outlook or Apple has its name and its colour here, and nothing is written there.
  const canEdit = (calendar: CalendarRow) =>
    !!calendar.outside || (!!calendar.may_write_all && !calendar.owner_name)

  //// Neoffice — who one's own calendar is shared with (ShareCalendarModal.vue): upstream has no sharing screen.
  const canShare = (calendar: CalendarRow) =>
    canEdit(calendar) && calendar.account === store.accountId
  const share = (calendar: CalendarRow) => {
    selected.value = calendar
    showShare.value = true
  }

  //// Neoffice — reads a calendar of Google, Outlook or Apple now, for somebody who has just changed something there.
  const readAgain = async (calendar: CalendarRow) => {
    const failed = __('This calendar could not be read.')
    try {
      const { trouble } = await outside.readAgain(calendar)
      if (trouble) raiseToast(trouble, 'error')
      else raiseToast(__('Calendar up to date'))
    } catch (error) {
      raiseToast(reasonOf(error, failed), 'error')
    }
  }

  const menuOptions = (calendar: CalendarRow, { visibility = false, sharing = false } = {}) => [
    {
      label: __('Edit'),
      icon: Pencil,
      condition: () => canEdit(calendar),
      onClick: () => edit(calendar),
    },
    //// Neoffice — see `readAgain`.
    ...(calendar.outside
      ? [{ label: __('Read again now'), icon: RefreshCw, onClick: () => readAgain(calendar) }]
      : []),
    //// Neoffice — see `share`.
    ...(sharing
      ? [
          {
            label: __('Share'),
            icon: Users,
            condition: () => canShare(calendar),
            onClick: () => share(calendar),
          },
        ]
      : []),
    ...(visibility
      ? [
          {
            label: calendar.visible ? __('Hide') : __('Show'),
            icon: calendar.visible ? EyeOff : Eye,
            onClick: () => toggleVisible(calendar),
          },
        ]
      : []),
    {
      label: __('Set as default'),
      icon: Pin,
      //// Neoffice — nothing is written in one from outside: no event starts there.
      condition: () => canEdit(calendar) && !calendar.default && !calendar.outside,
      onClick: () => makeDefault(calendar),
    },
    {
      //// Neoffice — one from outside is not deleted, it only stops being shown here.
      label: calendar.outside ? __('Remove', null, 'Calendars') : __('Delete'),
      icon: Trash2,
      theme: 'red' as const,
      condition: () => isDeletableCalendar(calendar),
      onClick: () => {
        selected.value = calendar
        showDelete.value = true
      },
    },
  ]

  function deleteSelected() {
    showEdit.value = false
    showDelete.value = true
  }

  const hasMenuOptions = (calendar: CalendarRow) =>
    menuOptions(calendar).some((option) => !option.condition || option.condition())

  return {
    selected,
    showEdit,
    showDelete,
    create,
    edit,
    canEdit,
    //// Neoffice — the window that shares a calendar: see `share`.
    showShare,
    share,
    canShare,
    toggleVisible,
    showWritten, //// Neoffice — see `showWritten`.
    menuOptions,
    hasMenuOptions,
    deleteSelected,
  }
}
