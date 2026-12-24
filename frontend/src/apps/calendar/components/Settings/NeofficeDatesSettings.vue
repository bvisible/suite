<!-- //// Neoffice — added file (no upstream equivalent): the lists of dates Neoffice adds to a person's calendars (tasks,
     leaves, bookings..., maintenance#1428), every one of them, with its switch. The menu leaves out a list that holds no
     date yet; here it stands with the others, so that whoever looks for it finds it. //// -->
<template>
  <SettingsPage :title="__('Dates of Neoffice')">
    <template v-if="dates.canChooseScope.value" #actions>
      <TabButtons
        :options="scopes"
        :model-value="dates.scope.value"
        @update:model-value="(scope) => dates.setScope(scope === 'all' ? 'all' : 'mine')"
      />
    </template>
    <ul class="divide-y divide-outline-gray-1">
      <li v-for="list in dates.lists.value" :key="list.name" class="flex items-center gap-3 py-2.5">
        <span
          class="size-2.5 shrink-0 rounded-full"
          :class="!list.visible && 'opacity-30'"
          :style="{ background: eventColor(calendarColor(store.calendars.data, list.name)) }"
        />
        <span
          class="min-w-0 flex-1 truncate text-base"
          :class="list.visible ? 'text-ink-gray-8' : 'text-ink-gray-5'"
        >
          {{ list._name }}
        </span>
        <span v-if="list.empty" class="shrink-0 text-sm text-ink-gray-5">{{
          __('No date yet')
        }}</span>
        <Switch
          :model-value="!!list.visible"
          :aria-label="list._name"
          @update:model-value="toggleVisible(list)"
        />
      </li>
    </ul>
  </SettingsPage>
</template>

<script setup lang="ts">
import { Switch, TabButtons } from 'frappe-ui'
import { computed } from 'vue'

import { useCalendarActions } from '@/apps/calendar/composables/useCalendarActions'
import { useNeofficeDates } from '@/apps/calendar/composables/useNeofficeDates'
import { userStore } from '@/apps/calendar/stores/user'
import { calendarColor } from '@/apps/calendar/utils/calendars'
import { eventColor } from '@/apps/calendar/utils/color'
import SettingsPage from '@/platform/settings/SettingsPage.vue'
import { translate as __ } from '@/platform/translation'

const store = userStore()
const dates = useNeofficeDates()
const { toggleVisible } = useCalendarActions()

const scopes = computed(() => [
  { label: __('My dates'), value: 'mine' },
  { label: __('Everyone’s dates'), value: 'all' },
])
</script>
