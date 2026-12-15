<template>
  <StatusPage
    role="alert"
    :title="__('This page did not load')"
    :description="__('Check your connection, then reload the page.')"
  >
    <Button variant="solid" @click="reload">{{ __('Reload') }}</Button>
    <Button variant="ghost" @click="goHome">{{ __('Go to Home') }}</Button>
  </StatusPage>
</template>

<script setup lang="ts">
import { Button } from 'frappe-ui'
import { computed } from 'vue'
import { useRoute } from 'vue-router'

import { translate as __ } from '@/platform/translation'
import StatusPage from '@/shell/StatusPage.vue'
import { isMobile } from '@/shell/useIsMobile'

const props = defineProps<{ phoneHome?: string }>()

const route = useRoute()

//// Neoffice — Suite's home is /suite/home (see router/index.ts): /home is the reader's own home, the desk.
const home = computed(() => (isMobile.value && props.phoneHome) || '/suite/home')

function reload() {
  const target = route.query.redirect
  //// Neoffice — Suite's home is /suite/home, not /home (frontend/src/router/index.ts).
  const path = typeof target === 'string' && /^\/(?!\/)/.test(target) ? target : '/suite/home'
  window.location.assign(path)
}

function goHome() {
  window.location.assign(home.value)
}
</script>
