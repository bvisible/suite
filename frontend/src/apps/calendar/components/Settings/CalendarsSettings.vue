<template>
  <!-- //// Neoffice — the page the gear of the menu opens: named « My calendars », its one action in ink. //// -->
  <SettingsPage :title="__('My calendars')">
    <template #actions>
      <Button
        icon-left="lucide-plus"
        :label="isMobile ? __('New', null, 'Calendars') : __('New calendar')"
        :variant="isMobile ? 'ghost' : 'solid'"
        :size="buttonSize"
        @click="create"
      />
    </template>
    <div class="flex flex-col gap-8">
      <SettingsSection v-for="group in groups" :key="group.key" :title="group.title">
        <div v-if="group.calendars.length" class="mt-2">
          <!-- //// Neoffice — the row is ours: whose it is, who sees it, and what comes from outside (CalendarSettingsRow.vue). //// -->
          <CalendarSettingsRow
            v-for="calendar in group.calendars"
            :key="calendar.name"
            :calendar
            :actions
          />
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
//// Neoffice — `onMounted` added; the badges, the colour and the menu of a row moved with it (CalendarSettingsRow.vue).
import { Button } from 'frappe-ui'
import { computed, onMounted } from 'vue'

import CalendarModal from '@/apps/calendar/components/Modals/CalendarModal.vue'
import DeleteCalendarModal from '@/apps/calendar/components/Modals/DeleteCalendarModal.vue'
//// Neoffice — see the template.
import ShareCalendarModal from '@/apps/calendar/components/Modals/ShareCalendarModal.vue'
import CalendarSettingsRow from '@/apps/calendar/components/Settings/CalendarSettingsRow.vue'
import { useCalendarActions } from '@/apps/calendar/composables/useCalendarActions'
import { useFrappeSite } from '@/apps/calendar/composables/useFrappeSite'
import { userStore } from '@/apps/calendar/stores/user'
//// Neoffice — EXTERNAL_ACCOUNT: what comes from outside is apart. The dates of the ERP have a page of their own.
import { calendarsByOwner, EXTERNAL_ACCOUNT } from '@/apps/calendar/utils/calendars'
import { isErpCalendar } from '@/apps/calendar/utils/erpDates'
import { useScreenSize } from '@/composables/useScreenSize'
import SettingsPage from '@/platform/settings/SettingsPage.vue'
import SettingsSection from '@/platform/settings/SettingsSection.vue'
import { translate as __ } from '@/platform/translation'

const store = userStore()
const { calendars } = store
const frappeSite = useFrappeSite()
const groups = computed(() => {
  //// Neoffice — the person's calendars, without the dates of the ERP (`virtual` rows, maintenance#1428), which have a page
  //// of their own; those from outside (Google, Outlook, Apple) apart from those a colleague shares.
  const listed = (calendars.data ?? []).filter((calendar) => !isErpCalendar(calendar))
  const outside = listed.filter((calendar) => calendar.account === EXTERNAL_ACCOUNT)
  const { own, shared, frappe } = calendarsByOwner(
    listed.filter((calendar) => calendar.account !== EXTERNAL_ACCOUNT),
    store.accountId,
  )
  //// Neoffice — three headings under the page's own title, where upstream repeats « My calendars ».
  return [
    { key: 'own', title: __('Mine', null, 'Calendars'), calendars: own },
    { key: 'shared', title: __('Shared with me', null, 'Calendars'), calendars: shared },
    { key: 'outside', title: __('From outside', null, 'Calendars'), calendars: outside },
    { key: 'frappe', title: frappeSite.value, calendars: frappe },
  ].filter((group) => group.key === 'own' || group.calendars.length)
})
const { isMobile } = useScreenSize()
const buttonSize = computed(() => (isMobile.value ? 'md' : 'sm'))
//// Neoffice — `actions`, handed whole to each row (upstream: the names the page uses); showShare added.
const actions = useCalendarActions()
const { selected, showEdit, showDelete, showShare, create, deleteSelected } = actions

//// Neoffice — a row says when a calendar from outside was last read: the list may be there since this morning.
onMounted(() => void calendars.refetch())
</script>
