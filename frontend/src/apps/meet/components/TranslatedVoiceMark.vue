<!-- //// Neoffice — added file (no upstream equivalent): the words of this person are being said in another language. -->
<template>
  <span
    class="pointer-events-none flex h-7 items-center gap-1.5 rounded-full bg-black/60 px-2 text-xs font-medium text-white"
    role="img"
    :aria-label="__('Being translated')"
    data-testid="translated-voice-mark"
  >
    <span class="lucide-audio-lines size-3.5 shrink-0" aria-hidden="true" />
    <span v-if="!isCompact" aria-hidden="true">{{
      __('translated', null, 'Translated voice')
    }}</span>
  </span>
</template>

<script setup lang="ts">
import { translate as __ } from '@/platform/translation'

defineProps<{ isCompact?: boolean }>()
</script>
