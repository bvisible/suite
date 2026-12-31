<!-- //// Neoffice — added file (no upstream equivalent): the card that asks each person whether their own voice may be
     captioned. The sister of SeanceConsentCard: not a modal, not red, no sound; yes and no weigh the same. -->
<template>
  <section
    class="pointer-events-auto w-80 max-w-[calc(100vw-2rem)] rounded-6 border border-outline-gray-2 bg-surface-gray-1 p-4 shadow-lg"
    role="region"
    aria-live="polite"
    :aria-label="__('Captions of this meeting')"
    data-testid="caption-consent-card"
  >
    <div class="flex items-start gap-3">
      <span
        class="mt-0.5 size-4 shrink-0 text-ink-gray-6"
        :class="isForHearing ? 'lucide-headphones' : 'lucide-captions'"
        aria-hidden="true"
      />
      <div class="min-w-0 flex-1">
        <h2 class="text-sm font-semibold text-ink-gray-9" data-testid="caption-consent-title">
          {{ title }}
        </h2>
        <p class="mt-1 text-p-sm text-ink-gray-7">
          {{
            canBeSaid
              ? __(
                  'If you agree, what you say is written on the screen, and said in another language by an artificial voice. Nothing is recorded.',
                )
              : __(
                  'If you agree, what you say is written on the screen, and translated for those who read another language. Nothing is recorded.',
                )
          }}
        </p>
        <p class="mt-1 text-p-sm text-ink-gray-7">
          {{ __('If other people are with you, please let them know.') }}
        </p>
      </div>
    </div>

    <div v-if="canBeSaid" class="mt-3 flex items-center justify-between gap-3">
      <span id="caption-consent-voice" class="text-p-sm text-ink-gray-7">
        {{ __('Your translated voice') }}
      </span>
      <TabButtons
        v-model="chosenVoice"
        :options="voiceOptions"
        aria-labelledby="caption-consent-voice"
        data-testid="caption-voice"
      />
    </div>

    <div class="mt-3 flex items-center gap-2">
      <Button
        class="flex-1"
        variant="subtle"
        size="sm"
        :label="__('I agree')"
        data-testid="caption-agree"
        @click="emit('answer', true, canBeSaid ? chosenVoice : undefined)"
      />
      <Button
        class="flex-1"
        variant="subtle"
        size="sm"
        :label="__('Not my voice')"
        data-testid="caption-decline"
        @click="emit('answer', false)"
      />
    </div>
  </section>
</template>

<script setup lang="ts">
import { Button, TabButtons } from 'frappe-ui'
import { computed, ref } from 'vue'

import { translate as __ } from '@/platform/translation'

import { translatedVoice } from '../data/mediaPreferences'
import type { TranslatedVoice } from '../utils/captionLanguages'

const props = defineProps<{
  /** Who turned captions on; null for the person who did, and while it is not known. */
  startedBy?: string | null
  /** They were turned on to hear the translation, not only to read. */
  isForHearing?: boolean
  /** The call server has a voice: a yes covers what is written and what is said. */
  canBeSaid?: boolean
}>()

const emit = defineEmits<{ answer: [allowed: boolean, voice?: TranslatedVoice] }>()

const title = computed(() => {
  if (props.isForHearing) {
    return props.startedBy
      ? __('{0} turned on the translation', [props.startedBy])
      : __('The translation is on')
  }
  return props.startedBy ? __('{0} turned on captions', [props.startedBy]) : __('Captions are on')
})

const chosenVoice = ref<TranslatedVoice>(translatedVoice.value)
const voiceOptions = computed(() => [
  { value: 'woman', label: __('Woman', null, 'Translated voice') },
  { value: 'man', label: __('Man', null, 'Translated voice') },
])
</script>
