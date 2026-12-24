<!-- //// Neoffice — added file (no upstream equivalent): one's calendars at Google, Outlook and Apple, in both directions:
     theirs shown here (suite/calendar/outside.py), and one's own shown there (PrivateAddress.vue). //// -->
<template>
  <SettingsPage :title="__('Google, Outlook, Apple')">
    <template v-if="choices.length" #actions>
      <AdaptiveDropdown :options="choices" :title="__('Add a calendar')" align="end">
        <Button
          icon-left="lucide-plus"
          :label="isMobile ? __('Add') : __('Add a calendar')"
          :variant="isMobile ? 'ghost' : 'solid'"
          :size="isMobile ? 'md' : 'sm'"
        />
      </AdaptiveDropdown>
    </template>
    <div class="flex flex-col gap-8">
      <SettingsSection v-if="choices.length || followed.length" :title="__('Shown here')">
        <template #actions>
          <Tooltip :text="explanation">
            <span
              class="lucide-lightbulb size-4 text-ink-gray-5"
              role="img"
              tabindex="0"
              :aria-label="explanation"
            />
          </Tooltip>
        </template>
        <div v-if="followed.length" class="mt-2">
          <CalendarSettingsRow
            v-for="calendar in followed"
            :key="calendar.name"
            :calendar
            :actions
          />
        </div>
        <p v-else class="mt-3 text-base text-ink-gray-5">{{ __('No calendar yet.') }}</p>
      </SettingsSection>
      <PrivateAddress />
    </div>

    <AddOutsideCalendarModal v-model="adding" :service="chosen" />
    <CalendarModal v-model="showEdit" :calendar="selected" @delete="actions.deleteSelected" />
    <DeleteCalendarModal v-model="showDelete" :calendar="selected" />
  </SettingsPage>
</template>

<script setup lang="ts">
import { Button, Tooltip } from 'frappe-ui'
import { computed, onMounted, ref } from 'vue'

import AddOutsideCalendarModal from '@/apps/calendar/components/Modals/AddOutsideCalendarModal.vue'
import CalendarModal from '@/apps/calendar/components/Modals/CalendarModal.vue'
import DeleteCalendarModal from '@/apps/calendar/components/Modals/DeleteCalendarModal.vue'
import CalendarSettingsRow from '@/apps/calendar/components/Settings/CalendarSettingsRow.vue'
import PrivateAddress from '@/apps/calendar/components/Settings/PrivateAddress.vue'
import { useCalendarActions } from '@/apps/calendar/composables/useCalendarActions'
import { reasonOf, useOutsideCalendars } from '@/apps/calendar/composables/useOutsideCalendars'
import { userStore } from '@/apps/calendar/stores/user'
import { raiseToast } from '@/apps/calendar/utils'
import { EXTERNAL_ACCOUNT } from '@/apps/calendar/utils/calendars'
import { outsideServices, type OutsideService } from '@/apps/calendar/utils/outsideCalendars'
import AdaptiveDropdown from '@/platform/feedback/AdaptiveDropdown.vue'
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

const adding = ref(false)
const chosen = ref<OutsideService>()
const choices = computed(() =>
  outsideServices()
    .filter(({ service }) => offered.value.includes(service))
    .map((service) => ({
      label: service.label,
      onClick: () => {
        chosen.value = service
        adding.value = true
      },
    })),
)
</script>
