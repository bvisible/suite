<!-- //// Neoffice — added file (no upstream equivalent): one's calendars at Google, Outlook and Apple, in both directions, each
     title saying which: theirs seen here (suite/calendar/outside.py), a button for each service, and one's own seen there
     (PrivateAddress.vue). //// -->
<template>
  <SettingsPage :title="__('Google, Outlook, Apple')">
    <div class="flex flex-col gap-8">
      <SettingsSection
        v-if="choices.length || followed.length"
        :title="__('See my Google, Outlook or Apple calendar in Neoffice')"
      >
        <template #actions><ReadingNote :text="explanation" /></template>
        <div
          v-if="choices.length"
          class="mt-3 flex flex-wrap gap-2 max-sm:grid max-sm:grid-cols-2"
          role="group"
          :aria-label="__('Add a calendar')"
        >
          <Button
            v-for="choice in choices"
            :key="choice.service"
            icon-left="lucide-plus"
            variant="outline"
            :size="isMobile ? 'lg' : 'md'"
            :label="choice.label"
            :tooltip="choice.title"
            @click="add(choice)"
          />
        </div>
        <div v-if="followed.length" class="mt-3">
          <CalendarSettingsRow
            v-for="calendar in followed"
            :key="calendar.name"
            :calendar
            :actions
          />
        </div>
      </SettingsSection>
      <PrivateAddress />
    </div>

    <AddOutsideCalendarModal v-model="adding" :service="chosen" />
    <CalendarModal v-model="showEdit" :calendar="selected" @delete="actions.deleteSelected" />
    <DeleteCalendarModal v-model="showDelete" :calendar="selected" />
  </SettingsPage>
</template>

<script setup lang="ts">
import { Button } from 'frappe-ui'
import { computed, onMounted, ref } from 'vue'

import AddOutsideCalendarModal from '@/apps/calendar/components/Modals/AddOutsideCalendarModal.vue'
import CalendarModal from '@/apps/calendar/components/Modals/CalendarModal.vue'
import DeleteCalendarModal from '@/apps/calendar/components/Modals/DeleteCalendarModal.vue'
import CalendarSettingsRow from '@/apps/calendar/components/Settings/CalendarSettingsRow.vue'
import PrivateAddress from '@/apps/calendar/components/Settings/PrivateAddress.vue'
import ReadingNote from '@/apps/calendar/components/Settings/ReadingNote.vue'
import { useCalendarActions } from '@/apps/calendar/composables/useCalendarActions'
import { reasonOf, useOutsideCalendars } from '@/apps/calendar/composables/useOutsideCalendars'
import { userStore } from '@/apps/calendar/stores/user'
import { raiseToast } from '@/apps/calendar/utils'
import { EXTERNAL_ACCOUNT } from '@/apps/calendar/utils/calendars'
import { outsideServices, type OutsideService } from '@/apps/calendar/utils/outsideCalendars'
import { useScreenSize } from '@/platform/phone-width'
import SettingsPage from '@/platform/settings/SettingsPage.vue'
import SettingsSection from '@/platform/settings/SettingsSection.vue'
import { translate as __ } from '@/platform/translation'

const store = userStore()
const { isMobile } = useScreenSize()
const actions = useCalendarActions()
const { selected, showEdit, showDelete } = actions
const { services } = useOutsideCalendars()

const explanation = __(
  'You see them here and in Neodesk, and you change them where they are. Neoffice reads them again every quarter of an hour. Nobody else sees them.',
)

const followed = computed(() =>
  (store.calendars.data ?? []).filter((calendar) => calendar.account === EXTERNAL_ACCOUNT),
)

const offered = ref<string[]>([])
onMounted(async () => {
  void store.calendars.refetch() //// When each was last read: the list may be there since this morning.
  try {
    offered.value = await services()
  } catch (error) {
    raiseToast(reasonOf(error, __('Could not read what can be added here.')), 'error')
  }
})

const choices = computed(() =>
  outsideServices().filter(({ service }) => offered.value.includes(service)),
)
const adding = ref(false)
const chosen = ref<OutsideService>()
const add = (service: OutsideService) => {
  chosen.value = service
  adding.value = true
}
</script>
