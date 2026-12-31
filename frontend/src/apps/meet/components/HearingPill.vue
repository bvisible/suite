<!-- //// Neoffice — added file (no upstream equivalent): says that the meeting is heard in another language, and in
     which one. Opened, it sets how loud the real voices stay, and stops the translation. -->
<template>
  <div class="flex shrink-0 justify-center px-3 pt-2">
    <Popover side="top" align="center">
      <template #trigger>
        <button
          ref="pill"
          type="button"
          class="flex h-8 items-center gap-2 rounded-full border border-outline-gray-2 bg-surface-gray-2 px-3 text-sm font-medium text-ink-gray-8 hover:bg-surface-gray-3 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-outline-gray-4"
          data-testid="hearing-pill"
        >
          <span class="lucide-headphones size-4 shrink-0" aria-hidden="true" />
          {{ heardIn(language) }}
          <span class="lucide-chevron-up size-3.5 shrink-0" aria-hidden="true" />
        </button>
      </template>
      <template #default="{ close }">
        <div
          class="w-80 max-w-[calc(100vw-2rem)] p-4"
          role="group"
          :aria-label="heardIn(language)"
          data-testid="hearing-card"
        >
          <template v-if="canSetVolume()">
            <LevelSlider
              :model-value="realVoiceLevel"
              :label="__('Real voices during the translation')"
              @update:model-value="setRealVoiceLevel"
            />
            <p class="mt-2 text-p-sm text-ink-gray-6">
              {{ __('Somebody who already speaks your language keeps their full voice.') }}
            </p>
          </template>
          <p v-else class="text-p-sm text-ink-gray-6">
            {{
              __(
                'On this device, the real voice is silent while its translation is said. Somebody who already speaks your language keeps their full voice.',
              )
            }}
          </p>
          <Button
            class="mt-3 w-full"
            variant="subtle"
            :label="__('Stop the translation')"
            data-testid="hearing-stop"
            @click="stop(close)"
          />
        </div>
      </template>
    </Popover>
  </div>
</template>

<script setup lang="ts">
import { Button, Popover } from 'frappe-ui'
import { onBeforeUnmount, useTemplateRef } from 'vue'

import { translate as __ } from '@/platform/translation'

import { realVoiceLevel, setRealVoiceLevel } from '../data/mediaPreferences'
import { heardIn, type SpokenLanguage } from '../utils/captionLanguages'
import { canSetVolume } from '../utils/media/VideoElementManager'
import LevelSlider from './LevelSlider.vue'

defineProps<{ language: SpokenLanguage }>()
const emit = defineEmits<{
  stop: []
  /** The pill goes away while it holds the focus, which would fall to the top of the page. */
  leaveFocus: []
}>()

const pill = useTemplateRef<HTMLButtonElement>('pill')
onBeforeUnmount(() => {
  if (pill.value && pill.value === document.activeElement) emit('leaveFocus')
})

function stop(close: () => void) {
  close()
  emit('stop')
}
</script>
