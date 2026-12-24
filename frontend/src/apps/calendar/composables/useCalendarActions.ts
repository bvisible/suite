import { Eye, EyeOff, Pencil, Pin, Trash2 } from 'lucide-vue-next'
import { ref } from 'vue'

import { api, client } from '@/api'
import { userStore } from '@/apps/calendar/stores/user'
import { raiseToast } from '@/apps/calendar/utils'
import { isDeletableCalendar, type CalendarRow } from '@/apps/calendar/utils/calendars'
//// Neoffice — see toggleVisible.
import { isErpCalendar } from '@/apps/calendar/utils/erpDates'
import { translate as __ } from '@/platform/translation'

export const useCalendarActions = () => {
  const store = userStore()

  const selected = ref<CalendarRow>()
  const showEdit = ref(false)
  const showDelete = ref(false)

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

  const create = () => edit(undefined)

  const edit = (calendar?: CalendarRow) => {
    selected.value = calendar
    showEdit.value = true
  }

  const canEdit = (calendar: CalendarRow) => !!calendar.may_write_all

  const menuOptions = (calendar: CalendarRow, { visibility = false } = {}) => [
    {
      label: __('Edit'),
      icon: Pencil,
      condition: () => canEdit(calendar),
      onClick: () => edit(calendar),
    },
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
      condition: () => canEdit(calendar) && !calendar.default,
      onClick: () => makeDefault(calendar),
    },
    {
      label: __('Delete'),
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
    toggleVisible,
    menuOptions,
    hasMenuOptions,
    deleteSelected,
  }
}
