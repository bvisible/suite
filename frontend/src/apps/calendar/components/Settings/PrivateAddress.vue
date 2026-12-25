<!-- //// Neoffice — added file (no upstream equivalent): the person's calendars as a private iCal address that Google,
     Outlook and Apple subscribe to (maintenance#1428, suite/calendar/feed.py). It publishes what the person sees on the
     calendar page, read-only. The address is a secret: it can be shown again, replaced (the old one stops working) or
     closed. A window of the menu until 24.12.2026, a section of the settings since. //// -->
<template>
  <SettingsSection :title="__('See my Neoffice calendars in Google, Outlook or Apple')">
    <template #actions><ReadingNote :text="explanation" /></template>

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
      <div class="text-p-sm text-ink-gray-7">
        <p>{{ __('Copy this address, then paste it in:') }}</p>
        <ul class="mt-1 list-disc space-y-1 pl-4">
          <li v-for="place in places" :key="place">{{ place }}</li>
        </ul>
      </div>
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
import { Button, createResource, TextInput } from 'frappe-ui'
import { computed, ref, useTemplateRef } from 'vue'

import ReadingNote from '@/apps/calendar/components/Settings/ReadingNote.vue'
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
  'Your own calendars and the dates of Neoffice shown here, to read only: not your Google calendar, nor those a colleague shares with you. Google and Outlook read the address every few hours, sometimes once a day. Keep it to yourself: whoever has it can read your calendars.',
)
//// Each in that service's own words, read in their help and in the menu of a Mac on 25.12.2026.
const places = [
  __('Google Calendar, on a computer: at the left, the “+” of “Other calendars”, then “From URL”.'),
  __('Outlook on the web: “Add calendar”, then “Subscribe from web”.'),
  __('Calendar on a Mac: “File”, then “New Calendar Subscription”.'),
]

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
