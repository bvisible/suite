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
      <span class="lucide-captions mt-0.5 size-4 shrink-0 text-ink-gray-6" aria-hidden="true" />
      <div class="min-w-0 flex-1">
        <h2 class="text-sm font-semibold text-ink-gray-9" data-testid="caption-consent-title">
          {{ startedBy ? __('{0} turned on captions', [startedBy]) : __('Captions are on') }}
        </h2>
        <p class="mt-1 text-p-sm text-ink-gray-7">
          {{
            __(
              'If you agree, what you say is written on the screen, and translated for those who read another language. Nothing is recorded.',
            )
          }}
        </p>
        <p class="mt-1 text-p-sm text-ink-gray-7">
          {{ __('If other people are with you, please let them know.') }}
        </p>
      </div>
    </div>

    <div class="mt-3 flex items-center gap-2">
      <Button
        class="flex-1"
        variant="subtle"
        size="sm"
        :label="__('I agree')"
        data-testid="caption-agree"
        @click="emit('answer', true)"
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
import { Button } from 'frappe-ui'

import { translate as __ } from '@/platform/translation'

defineProps<{
  /** Who turned captions on; null for the person who did, and while it is not known. */
  startedBy?: string | null
}>()

const emit = defineEmits<{ answer: [allowed: boolean] }>()
</script>
