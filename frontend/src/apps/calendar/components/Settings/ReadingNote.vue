<!-- //// Neoffice — added file (no upstream equivalent): beside the title of a section whose calendars are only read: the mark
     « to read » of the menu, and how often they are read again under the bulb. //// -->
<template>
  <span class="flex shrink-0 items-center gap-1 text-sm text-ink-gray-5">
    <span class="lucide-eye size-3.5" aria-hidden="true" />
    {{ __('To read') }}
  </span>
  <Tooltip :text>
    <span
      class="lucide-lightbulb size-4 shrink-0 text-ink-gray-5"
      role="img"
      tabindex="0"
      :aria-label="text"
    />
  </Tooltip>
</template>

<script setup lang="ts">
import { Tooltip } from 'frappe-ui'

import { translate as __ } from '@/platform/translation'

defineProps<{ text: string }>()
</script>
