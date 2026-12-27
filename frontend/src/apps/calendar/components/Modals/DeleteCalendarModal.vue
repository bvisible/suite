<template>
  <AdaptiveDialog
    v-model:open="show"
    v-bind="{
      //// Neoffice — `words`: one from outside only stops being shown here.
      title: words.title,
      message: words.message,
      icon: 'lucide-trash-2',
      theme: 'red',
      actions: [
        {
          label: words.action, //// Neoffice — see `words`.
          variant: 'solid',
          theme: 'red',
          loading: deleteCalendar.isPending,
          onClick: () => deleteCalendarSubmit(),
        },
      ],
    }"
  />
</template>

<script setup lang="ts">
import { computed } from 'vue' //// Neoffice — see `words`.

import { api, useMutation } from '@/api'
import { raiseToast } from '@/apps/calendar/utils'
import type { CalendarRow } from '@/apps/calendar/utils/calendars'
import AdaptiveDialog from '@/platform/feedback/AdaptiveDialog.vue'
import { translate as __ } from '@/platform/translation'

const show = defineModel<boolean>({ required: true })

const { calendar } = defineProps<{ calendar?: CalendarRow }>()

//// Neoffice — the people it is shared with lose it too, and nothing said so.
const sharedWith = () => {
  const people = calendar?.share_with ?? []
  if (!people.length) return ''
  if (people.length > 1) return `${__('Shared with {0} people', [people.length])}. `
  const [{ _name: person }] = people
  return `${person ? __('Shared with {0}', [person]) : __('Shared with 1 person')}. `
}

//// Neoffice — a calendar the person follows at Google, Outlook or Apple is not deleted: nothing changes there.
const words = computed(() => {
  const name = calendar?._name ?? ''
  if (calendar?.outside)
    return {
      title: __('Remove {0}?', [name], 'Calendars'),
      message: __('It no longer shows in Neoffice. Nothing changes where it comes from.'),
      action: __('Remove', null, 'Calendars'),
      done: __('Calendar removed'),
    }
  return {
    title: __('Delete {0}?', [name]),
    //// Neoffice — `sharedWith`, above.
    message: `${sharedWith()}${__("Every event on this calendar will be deleted too. This can't be undone.")}`,
    action: __('Delete'),
    done: __('Calendar deleted'),
  }
})

const deleteCalendar = useMutation(api.calendar.calendars.delete)
async function deleteCalendarSubmit() {
  if (!calendar) return
  const { done } = words.value //// Neoffice — said before the row leaves the list.
  await deleteCalendar.run({ account: calendar.account, id: calendar.id })
  raiseToast(done)
  show.value = false
}
</script>
