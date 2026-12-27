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

//// Neoffice — Suite's home is /suite/home here too.
const RELOAD_BASE = 'https://suite.invalid'

function safeReloadPath(target: unknown): string {
  //// Neoffice — Suite's home is /suite/home, not /home (frontend/src/router/index.ts).
  if (typeof target !== 'string' || !target.startsWith('/')) return '/suite/home'
  try {
    const resolved = new URL(target, RELOAD_BASE)
    if (
      resolved.origin !== RELOAD_BASE ||
      !resolved.pathname.startsWith('/') ||
      resolved.pathname.startsWith('//')
    ) {
      //// Neoffice — Suite's home is /suite/home, not /home (frontend/src/router/index.ts).
      return '/suite/home'
    }
    const path = `${resolved.pathname}${resolved.search}${resolved.hash}`
    //// Neoffice — Suite's home is /suite/home, not /home (frontend/src/router/index.ts).
    if (new URL(path, RELOAD_BASE).origin !== RELOAD_BASE) return '/suite/home'
    return path
  } catch {
    //// Neoffice — Suite's home is /suite/home, not /home (frontend/src/router/index.ts).
    return '/suite/home'
  }
}

function reload() {
  window.location.assign(safeReloadPath(route.query.redirect))
}

function goHome() {
  window.location.assign(home.value)
}
</script>
