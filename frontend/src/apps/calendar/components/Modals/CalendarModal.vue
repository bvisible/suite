<template>
  <AdaptiveDialog
    v-model:open="show"
    v-bind="{
      title: isNew ? __('New calendar') : __('Edit calendar'),
      actions,
    }"
  >
    <template #default>
      <div class="space-y-4">
        <FormControl
          v-model="form.name"
          :label="__('Name')"
          :placeholder="__('Personal')"
          autofocus
          required
          :error="saveError"
          @keydown.enter="form.name.trim() && (isNew || isDirty) && save()"
        />
        <FormControl
          v-model="form.color"
          type="select"
          :label="__('Color')"
          :options="colorOptions"
        >
          <template #item-prefix="{ item }">
            <span
              class="size-2.5 shrink-0 rounded-full"
              :style="{ background: eventColor(item.value) }"
            />
          </template>
        </FormControl>
        <FormControl
          v-if="canBeDefault"
          v-model="form.default"
          type="checkbox"
          :label="__('Set as default calendar')"
        />
        <!-- //// Neoffice — share with colleagues: upstream has no sharing screen (CalendarSharing.vue). //// -->
        <CalendarSharing v-if="canShare && calendar" :key="calendar.name" :calendar />
      </div>
    </template>
  </AdaptiveDialog>
</template>

<script setup lang="ts">
import { FormControl, type DialogAction } from 'frappe-ui'
import { computed, reactive, watch } from 'vue'

import { api, useMutation } from '@/api'
//// Neoffice — see the template.
import CalendarSharing from '@/apps/calendar/components/Modals/CalendarSharing.vue'
import { userStore } from '@/apps/calendar/stores/user'
import { raiseToast } from '@/apps/calendar/utils'
//// Neoffice — the colours are in a file of their own (utils/palette.ts): twelve, said by the server, in place of upstream's seven.
import { isDeletableCalendar, type CalendarRow } from '@/apps/calendar/utils/calendars'
import { eventColor } from '@/apps/calendar/utils/color'
//// Neoffice — see above: what the picker lists, and where it starts.
import * as choices from '@/apps/calendar/utils/colorChoices'
import { failureLine } from '@/platform/feedback'
import AdaptiveDialog from '@/platform/feedback/AdaptiveDialog.vue'
import { translate as __ } from '@/platform/translation'

const show = defineModel<boolean>()

const { calendar } = defineProps<{ calendar?: CalendarRow }>()
const emit = defineEmits<{
  delete: []
}>()

const store = userStore()

const isNew = computed(() => !calendar)

const form = reactive({ name: '', color: '', default: false })

const canBeDefault = computed(() => !!calendar && !calendar.default)
//// Neoffice — one's own calendar of a mail account: the calendar kept in Neoffice (no mailbox) is not shared.
const canShare = computed(
  () => !!calendar?.may_write_all && calendar.account === store.accountId && !store.isLocal,
)

//// Neoffice — see utils/colorChoices.ts: upstream gave a calendar without a colour one by its rank in the list.
const startingColor = () => choices.startingColor(calendar, store.calendars.data)
const colorOptions = computed(() => choices.colorChoices(startingColor()))

watch(show, (open) => {
  if (!open) return

  createCalendar.reset()
  editCalendar.reset()
  form.name = calendar?._name ?? ''
  form.color = startingColor()
  form.default = false
})

const isDirty = computed(
  () => form.name.trim() !== calendar?._name || form.color !== startingColor() || form.default,
)
const isSaveBlocked = computed(() => !form.name.trim() || (!isNew.value && !isDirty.value))

const onSaved = (message: string) => {
  raiseToast(message)
  show.value = false
  store.calendars.refetch().catch(() => {})
}

const createCalendar = useMutation(api.calendar.calendars.create, { silent: true })
const editCalendar = useMutation(api.calendar.calendars.update, { silent: true })
const saveError = computed(() => failureLine(createCalendar.error ?? editCalendar.error))
const savePending = computed(() => createCalendar.isPending || editCalendar.isPending)
const save = async () => {
  if (isNew.value) {
    await createCalendar.run({ account: store.accountId, name: form.name, color: form.color })
    onSaved(__('Calendar created'))
  } else if (calendar) {
    await editCalendar.run({
      account: calendar.account,
      id: calendar.id,
      name: form.name,
      color: form.color,
      default: form.default,
    })
    onSaved(__('Calendar updated'))
  }
}

const actions = computed(() => {
  const saveAction: DialogAction = {
    label: __('Save'),
    variant: 'solid',
    disabled: isSaveBlocked.value,
    loading: savePending.value,
    onClick: () => save(),
  }
  if (!calendar || !isDeletableCalendar(calendar)) {
    return [saveAction]
  }

  const deleteAction: DialogAction & { class: string } = {
    label: __('Delete'),
    theme: 'red',
    class: 'me-auto',
    onClick: () => emit('delete'),
  }

  return [deleteAction, saveAction]
})
</script>
