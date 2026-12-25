<!-- //// Neoffice — added file (no upstream equivalent): adds a person's calendar of Google, Outlook or Apple, by the private
     address that service gives (suite/calendar/outside.py). The address is a password: hidden as it is typed, sent once, and
     shown by nothing afterwards. //// -->
<template>
  <AdaptiveDialog v-model:open="show" :title="service?.title" :actions>
    <template #title>
      <p class="mb-1 text-xs-medium uppercase tracking-wider text-ink-gray-5">
        {{ __('Google, Outlook, Apple') }}
      </p>
      <h3 class="neo-cal-title text-ink-gray-9">{{ service?.title }}</h3>
    </template>
    <template #default>
      <ol class="flex flex-col gap-4">
        <li v-for="(step, index) in service?.steps" :key="step" class="flex gap-3">
          <span :class="NUMBER">{{ index + 1 }}</span>
          <div class="min-w-0 flex-1">
            <p class="text-p-base text-ink-gray-8">{{ step }}</p>
            <Button
              v-if="!index && service?.page && !isMobile"
              class="mt-2"
              variant="outline"
              icon-right="lucide-external-link"
              :label="service.page.label"
              :href="service.page.href"
            />
          </div>
        </li>
        <li class="flex gap-3">
          <span :class="NUMBER">{{ (service?.steps.length ?? 0) + 1 }}</span>
          <div class="min-w-0 flex-1">
            <label class="mb-2 block text-p-base text-ink-gray-8" :for="field">
              {{ __('Paste the address here.') }}
            </label>
            <!-- //// Hidden by its look and not by its type: a browser offers to keep what is typed in a password field. //// -->
            <TextInput
              :id="field"
              v-model="address"
              class="neo-cal-secret"
              variant="outline"
              size="lg"
              autocomplete="off"
              spellcheck="false"
              autofocus
              :aria-invalid="!!refused"
              :aria-describedby="refused ? `${field}-refused` : undefined"
              @keydown.enter="add()"
            />
            <p
              v-if="refused"
              :id="`${field}-refused`"
              class="mt-2 text-p-sm text-ink-red-7"
              role="alert"
            >
              {{ refused }}
            </p>
          </div>
        </li>
      </ol>
    </template>
  </AdaptiveDialog>
</template>

<script setup lang="ts">
import { Button, TextInput, type DialogAction } from 'frappe-ui'
import { computed, ref, useId, watch } from 'vue'

import '@/apps/calendar/neodeskLook.css' //// The title in Forum, also from another app's settings.

import { reasonOf, useOutsideCalendars } from '@/apps/calendar/composables/useOutsideCalendars'
import { raiseToast } from '@/apps/calendar/utils'
import type { OutsideService } from '@/apps/calendar/utils/outsideCalendars'
import AdaptiveDialog from '@/platform/feedback/AdaptiveDialog.vue'
import { useScreenSize } from '@/platform/phone-width'
import { translate as __ } from '@/platform/translation'

const NUMBER =
  'flex size-6 shrink-0 items-center justify-center rounded-full bg-surface-gray-2 text-sm-medium text-ink-gray-8'

const show = defineModel<boolean>()
const { service } = defineProps<{ service?: OutsideService }>()
const { follow } = useOutsideCalendars()
const { isMobile } = useScreenSize()

const field = useId()
const address = ref('')
const refused = ref('')
const reading = ref(false)

watch(show, () => {
  address.value = refused.value = ''
})

//// The calendar is read before it is added: a wrong address is said here, and nothing is kept of it. Reading takes seconds:
//// pressed again meanwhile, the button or Enter asks nothing more.
const add = async () => {
  if (!service || !address.value.trim() || reading.value) return
  refused.value = ''
  reading.value = true
  try {
    await follow(service.service, address.value.trim())
  } catch (error) {
    refused.value = reasonOf(error, __('This calendar could not be added.'))
    return
  } finally {
    reading.value = false
  }
  show.value = false
  raiseToast(__('Calendar added'))
}

const actions = computed<DialogAction[]>(() => [
  { label: __('Cancel'), variant: 'outline', onClick: ({ close }) => close() },
  {
    label: __('Add'),
    variant: 'solid',
    disabled: !address.value.trim(),
    loading: reading.value,
    onClick: add,
  },
])
</script>
