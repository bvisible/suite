<!-- //// Neoffice — added file (no upstream equivalent): the person's calendars as a private iCal address that Google,
     Outlook and Apple subscribe to (maintenance#1428, suite/calendar/feed.py). It publishes what the person sees on the
     calendar page, read-only. The address is a secret: it can be shown again, replaced (the old one stops working) or
     closed. A window of the menu until 24.12.2026, a section of the settings since. //// -->
<template>
  <SettingsSection :title="__('My calendars on my phone, in Google or Outlook')">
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

    <div v-if="address.enabled" class="mt-3 flex flex-col gap-4">
      <div class="flex items-center gap-2">
        <TextInput
          ref="field"
          class="min-w-0 flex-1"
          readonly
          :model-value="address.url"
          :aria-label="__('Your private address')"
          @focus="selectAddress"
        />
        <Button :label="__('Copy')" icon-left="lucide-copy" @click="copy" />
      </div>
      <ul class="list-disc space-y-1 pl-4 text-sm text-ink-gray-6">
        <li>{{ __('Google Calendar: Other calendars, From URL.') }}</li>
        <li>{{ __('Outlook: Add calendar, Subscribe from web.') }}</li>
        <li>{{ __('Apple Calendar: File, New Calendar Subscription.') }}</li>
      </ul>
      <div class="flex gap-2">
        <Button
          :theme="confirming ? 'red' : 'gray'"
          :label="
            confirming
              ? __('The current address stops working. Click again to confirm.')
              : __('New address')
          "
          :loading="busy"
          @click="renew"
        />
        <Button :label="__('Stop sharing')" :loading="busy" @click="stop.submit()" />
      </div>
    </div>
    <Button
      v-else-if="load.data"
      class="mt-3"
      :label="__('Create a private address')"
      :loading="busy"
      @click="enable.submit()"
    />
  </SettingsSection>
</template>

<script setup lang="ts">
import { Button, createResource, TextInput, Tooltip } from 'frappe-ui'
import { computed, ref, useTemplateRef } from 'vue'

import { raiseToast } from '@/apps/calendar/utils'
import SettingsSection from '@/platform/settings/SettingsSection.vue'
import { translate as __ } from '@/platform/translation'

interface Address {
  enabled: boolean
  url: string
}

const address = ref<Address>({ enabled: false, url: '' })
const confirming = ref(false)
const field = useTemplateRef<{ inputElement: HTMLInputElement | null }>('field')

const explanation = __(
  'They show what you see here, and cannot change it. Google reads it every few hours, Outlook and Apple within the hour. Keep the address to yourself: whoever has it can read your calendars.',
)

const take = (answer: Address) => {
  address.value = { enabled: !!answer.enabled, url: answer.url || '' }
  confirming.value = false
}
const failed = (message: string) => (error: { messages?: string[] }) =>
  raiseToast(error?.messages?.[0] || message, 'error')

const load = createResource({
  url: 'suite.calendar.feed.get_calendar_feed',
  auto: true,
  onSuccess: take,
  onError: failed(__('Could not read your sharing.')),
})
const enable = createResource({
  url: 'suite.calendar.feed.enable_calendar_feed',
  onSuccess: take,
  onError: failed(__('Could not create the address.')),
})
const regenerate = createResource({
  url: 'suite.calendar.feed.regenerate_calendar_feed',
  onSuccess: (answer: Address) => {
    take(answer)
    raiseToast(__('New address created. The previous one no longer works.'))
  },
  onError: failed(__('Could not create a new address.')),
})
const stop = createResource({
  url: 'suite.calendar.feed.disable_calendar_feed',
  onSuccess: (answer: Address) => {
    take(answer)
    raiseToast(__('Sharing stopped.'))
  },
  onError: failed(__('Could not stop sharing.')),
})

const busy = computed(() => enable.loading || regenerate.loading || stop.loading)

// A new address replaces the one that was given, wherever it was pasted: asked twice.
function renew() {
  if (!confirming.value) {
    confirming.value = true
    return
  }
  regenerate.submit()
}

const selectAddress = () => field.value?.inputElement?.select()

async function copy() {
  try {
    await navigator.clipboard.writeText(address.value.url)
    raiseToast(__('Address copied.'))
  } catch {
    selectAddress()
    raiseToast(__('Select the address and copy it.'), 'error')
  }
}
</script>
