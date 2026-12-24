<!-- //// Neoffice — added file (no upstream equivalent): one calendar in the settings, the same row on « My calendars » and on
     « Google, Outlook, Apple »: its colour, its name, whose it is and who sees it, or when it was last read, then its menu.
     Upstream writes this row in CalendarsSettings.vue. //// -->
<template>
  <SettingsListRow
    :title="calendar._name ?? ''"
    :options="options"
    :openable="actions.canEdit(calendar)"
    @open="actions.edit(calendar)"
  >
    <span class="flex min-w-0 flex-1 flex-col py-2 max-sm:py-3">
      <span class="flex min-w-0 items-center gap-2 max-sm:gap-3">
        <span
          class="size-2.5 shrink-0 rounded-full"
          :class="!calendar.visible && 'opacity-30'"
          :style="{ background: eventColor(calendarColor([calendar], calendar.name)) }"
        />
        <span
          class="truncate text-base"
          :class="calendar.visible ? 'text-ink-gray-8' : 'text-ink-gray-4'"
        >
          {{ calendar._name }}
        </span>
        <Badge v-if="calendar.default" :label="__('Default')" size="sm" class="shrink-0" />
        <Badge v-if="!calendar.visible" :label="__('Hidden')" size="sm" class="shrink-0" />
        <span class="ml-auto shrink-0 pl-3 pr-2 text-sm text-ink-gray-5">{{
          standing(calendar)
        }}</span>
      </span>
      <!-- //// Only when something is wrong: why it is not read any more. //// -->
      <span
        v-if="calendar.outside?.trouble"
        class="mt-1 flex items-start gap-1.5 pl-[18px] text-p-sm text-ink-amber-7 max-sm:pl-[22px]"
      >
        <span class="lucide-triangle-alert mt-0.5 size-3.5 shrink-0" aria-hidden="true" />
        {{ calendar.outside.trouble }}
      </span>
    </span>
    <!-- //// A calendar of one's own is shared from its row; on a phone, from the row's menu. //// -->
    <template #action>
      <Button
        v-if="!isMobile && actions.canShare(calendar)"
        class="ml-3 mr-1 shrink-0"
        variant="outline"
        :label="__('Share')"
        @click="actions.share(calendar)"
      />
    </template>
  </SettingsListRow>
</template>

<script setup lang="ts">
import { Badge, Button } from 'frappe-ui'
import { computed } from 'vue'

import type { useCalendarActions } from '@/apps/calendar/composables/useCalendarActions'
import { useStanding } from '@/apps/calendar/composables/useStanding'
import { calendarColor, type CalendarRow } from '@/apps/calendar/utils/calendars'
import { eventColor } from '@/apps/calendar/utils/color'
import { useScreenSize } from '@/platform/phone-width'
import SettingsListRow from '@/platform/settings/SettingsListRow.vue'
import { translate as __ } from '@/platform/translation'

const { calendar, actions } = defineProps<{
  calendar: CalendarRow
  /** The page's own: its windows open from the row. */
  actions: ReturnType<typeof useCalendarActions>
}>()

const { isMobile } = useScreenSize()
const { standing } = useStanding()

//// `sharing`: on a phone the row has no button of its own.
const options = computed(() =>
  actions.menuOptions(calendar, { visibility: true, sharing: isMobile.value }),
)
</script>
