<!-- //// Neoffice — added file (no upstream equivalent): one's calendars at Google, Outlook and Apple, in both directions. //// -->
<template>
  <SettingsPage :title="__('Google, Outlook, Apple')">
    <PrivateAddress />
  </SettingsPage>
</template>

<script setup lang="ts">
import PrivateAddress from '@/apps/calendar/components/Settings/PrivateAddress.vue'
import SettingsPage from '@/platform/settings/SettingsPage.vue'
import { translate as __ } from '@/platform/translation'
</script>
