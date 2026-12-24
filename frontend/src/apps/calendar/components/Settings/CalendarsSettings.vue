<template>
  <!-- //// Neoffice — the page the gear of the menu opens: named « My calendars », its one action in ink. //// -->
  <SettingsPage :title="__('My calendars')">
    <template #actions>
      <Button
        icon-left="lucide-plus"
        :label="isMobile ? __('New') : __('New calendar')"
        :variant="isMobile ? 'ghost' : 'solid'"
        :size="buttonSize"
        @click="create"
      />
    </template>
    <div class="flex flex-col gap-8">
      <SettingsSection v-for="group in groups" :key="group.key" :title="group.title">
        <div v-if="group.calendars.length" class="mt-2">
          <SettingsListRow
            v-for="calendar in group.calendars"
            :key="calendar.name"
            :title="calendar._name ?? ''"
            :options="rowOptions(calendar)"
            :openable="canEdit(calendar)"
            @open="edit(calendar)"
          >
            <span class="flex min-w-0 flex-1 items-center gap-2 py-2 max-sm:gap-3 max-sm:py-3">
              <span
                class="size-2.5 shrink-0 rounded-full"
                :class="!calendar.visible && 'opacity-30'"
                :style="{ background: eventColor(calendarColor(calendars.data, calendar.name)) }"
              />
              <span
                class="truncate text-base"
                :class="calendar.visible ? 'text-ink-gray-8' : 'text-ink-gray-4'"
              >
                {{ calendar._name }}
              </span>
              <Badge v-if="calendar.default" :label="__('Default')" size="sm" class="shrink-0" />
              <Badge v-if="!calendar.visible" :label="__('Hidden')" size="sm" class="shrink-0" />
              <!-- //// Neoffice — whose it is, who sees it. //// -->
              <span class="ml-auto shrink-0 pl-3 text-sm text-ink-gray-5">
                {{ standing(calendar) }}
              </span>
            </span>
            <!-- //// Neoffice — a calendar of one's own is shared from its row; on a phone, from the row's menu. //// -->
            <template #action>
              <Button
                v-if="!isMobile && canShare(calendar)"
                class="ml-3 mr-1 shrink-0"
                variant="outline"
                :label="__('Share')"
                @click="share(calendar)"
              />
            </template>
          </SettingsListRow>
        </div>
      </SettingsSection>
    </div>

    <CalendarModal v-model="showEdit" :calendar="selected" @delete="deleteSelected" />
    <DeleteCalendarModal v-model="showDelete" :calendar="selected" />
    <!-- //// Neoffice — upstream has no sharing screen. //// -->
    <ShareCalendarModal v-model="showShare" :calendar="selected" />
  </SettingsPage>
</template>

<script setup lang="ts">
import { Badge, Button } from 'frappe-ui'
import { computed } from 'vue'

import CalendarModal from '@/apps/calendar/components/Modals/CalendarModal.vue'
import DeleteCalendarModal from '@/apps/calendar/components/Modals/DeleteCalendarModal.vue'
//// Neoffice — see the template.
import ShareCalendarModal from '@/apps/calendar/components/Modals/ShareCalendarModal.vue'
import { useCalendarActions } from '@/apps/calendar/composables/useCalendarActions'
//// Neoffice — whose each calendar is and who sees it, in words; and what comes from outside.
import { useStanding } from '@/apps/calendar/composables/useStanding'
import { userStore } from '@/apps/calendar/stores/user'
import {
  calendarColor,
  calendarsByOwner,
  EXTERNAL_ACCOUNT,
  type CalendarRow,
} from '@/apps/calendar/utils/calendars'
import { eventColor } from '@/apps/calendar/utils/color'
//// Neoffice — the dates of the ERP have a page of their own.
import { isErpCalendar } from '@/apps/calendar/utils/erpDates'
import { useScreenSize } from '@/composables/useScreenSize'
import SettingsListRow from '@/platform/settings/SettingsListRow.vue'
import SettingsPage from '@/platform/settings/SettingsPage.vue'
import SettingsSection from '@/platform/settings/SettingsSection.vue'
import { translate as __ } from '@/platform/translation'

const store = userStore()
const { calendars } = store
//// Neoffice — see the end of a row.
const { standing } = useStanding()
const groups = computed(() => {
  //// Neoffice — the person's calendars, without the dates of the ERP (`virtual` rows, maintenance#1428), which have a page
  //// of their own; those from outside (Google, Outlook, Apple) apart from those a colleague shares.
  const listed = (calendars.data ?? []).filter((calendar) => !isErpCalendar(calendar))
  const outside = listed.filter((calendar) => calendar.account === EXTERNAL_ACCOUNT)
  const { own, shared } = calendarsByOwner(
    listed.filter((calendar) => calendar.account !== EXTERNAL_ACCOUNT),
    store.accountId,
  )
  //// Neoffice — three headings under the page's own title, where upstream repeats « My calendars ».
  return [
    { key: 'own', title: __('Mine', null, 'Calendars'), calendars: own },
    { key: 'shared', title: __('Shared with me', null, 'Calendars'), calendars: shared },
    { key: 'outside', title: __('From outside', null, 'Calendars'), calendars: outside },
  ].filter((group) => group.key === 'own' || group.calendars.length)
})
const { isMobile } = useScreenSize()
const buttonSize = computed(() => (isMobile.value ? 'md' : 'sm'))
//// Neoffice — showShare, share, canShare added.
const {
  selected,
  showEdit,
  showDelete,
  showShare,
  create,
  edit,
  share,
  canEdit,
  canShare,
  menuOptions,
  deleteSelected,
} = useCalendarActions()

//// Neoffice — `sharing`: on a phone the row has no button of its own.
const rowOptions = (calendar: CalendarRow) =>
  menuOptions(calendar, { visibility: true, sharing: isMobile.value })
</script>
