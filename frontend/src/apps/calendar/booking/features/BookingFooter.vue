<template>
  <footer
    class="flex items-center justify-center gap-1.5 px-4 pb-6 pt-2 text-sm sm:pt-6 text-ink-gray-5"
  >
    <img :src="calendarLogo" alt="" class="size-4" />
    <!-- //// Neoffice — our own name on a page the site's customers read; upstream signs it with its product's. -->
    <span>{{ __('Neoffice') }}</span>
  </footer>
</template>

<script setup lang="ts">
import { calendarLogo } from '@/platform/brand'
import { translate as __ } from '@/platform/translation'
</script>
