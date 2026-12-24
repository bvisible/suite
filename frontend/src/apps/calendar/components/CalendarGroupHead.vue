<!-- //// Neoffice — added file (no upstream equivalent): the head of one list of calendars in the phone's sheet. The person's own
     carry the gear of all the calendars' settings; the dates of Neoffice, which are counted, fold under their title. -->
<script setup lang="ts">
import type { CalendarGroup } from '@/apps/calendar/composables/useCalendarMenu'

defineProps<{ group: CalendarGroup; folded: boolean }>()
const emit = defineEmits<{ fold: [folded: boolean]; settings: [] }>()
</script>

<template>
  <div class="text-ink-gray-5 relative px-3 pb-1 pt-3 text-sm">
    <button
      v-if="group.count"
      type="button"
      class="relative flex w-full items-center gap-1.5 after:absolute after:-inset-y-3 after:inset-x-0"
      :aria-expanded="!folded"
      @click="emit('fold', !folded)"
    >
      <span
        class="lucide-chevron-down size-3.5 transition-transform"
        :class="folded && '-rotate-90'"
        aria-hidden="true"
      />
      <span class="flex-1 text-left">{{ group.label }}</span>
      <span>{{ group.count }}</span>
    </button>
    <template v-else>
      {{ group.label }}
      <button
        v-if="group.key === 'mine'"
        type="button"
        class="text-ink-gray-5 absolute right-2 top-3 flex size-4 items-center justify-center after:absolute after:-inset-3"
        :aria-label="__('Calendar settings')"
        @click="emit('settings')"
      >
        <span class="lucide-settings size-3.5" aria-hidden="true" />
      </button>
    </template>
  </div>
</template>
