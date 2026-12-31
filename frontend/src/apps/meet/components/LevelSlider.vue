<!-- //// Neoffice — added file (no upstream equivalent): a level set by a drag, a tap, or « − » and « + ». The model of
     our design system (§6.24, components/forms/LevelSlider.jsx): the signal colour fills the track, the buttons are
     always there, five by five. frappe-ui's Slider has neither. -->
<template>
  <div class="flex flex-col gap-1">
    <div class="flex justify-between gap-3 text-sm text-ink-gray-6">
      <label :for="id">{{ label }}</label>
      <span class="shrink-0 tabular-nums text-ink-gray-9">{{ model }} %</span>
    </div>
    <div class="flex items-center gap-2">
      <button
        type="button"
        class="level-step"
        :aria-label="__('Quieter')"
        :disabled="model <= 0"
        @click="set(model - STEP)"
      >
        −
      </button>
      <input
        :id="id"
        class="level-input"
        type="range"
        min="0"
        max="100"
        :step="STEP"
        :value="model"
        :aria-valuetext="`${model} %`"
        :style="{ '--fill': `${model}%` }"
        @input="set(Number(($event.target as HTMLInputElement).value))"
      />
      <button
        type="button"
        class="level-step"
        :aria-label="__('Louder')"
        :disabled="model >= 100"
        @click="set(model + STEP)"
      >
        +
      </button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { useId } from 'vue'

import { translate as __ } from '@/platform/translation'

const STEP = 5

defineProps<{ label: string }>()
/** Percent. */
const model = defineModel<number>({ required: true })
const id = useId()

function set(level: number) {
  model.value = Math.min(100, Math.max(0, level))
}
</script>

<style scoped>
.level-step {
  flex: none;
  width: 26px;
  height: 26px;
  border: 1px solid var(--outline-gray-2);
  border-radius: 6px;
  color: var(--ink-gray-9);
  line-height: 1;
}
.level-step:hover:not(:disabled) {
  background: var(--surface-gray-3);
}
.level-step:focus-visible {
  outline: 2px solid var(--outline-gray-4);
  outline-offset: 1px;
}
.level-step:disabled {
  opacity: 0.5;
}
.level-input {
  --signal: #f55d1a; /* the accent of our design system, signal-400 */
  flex: 1;
  min-width: 0;
  height: 28px;
  margin: 0;
  padding: 0;
  border: 0;
  background: transparent;
  cursor: pointer;
  appearance: none;
}
.level-input::-webkit-slider-runnable-track {
  height: 4px;
  border-radius: 999px;
  background: linear-gradient(
    to right,
    var(--signal) var(--fill),
    var(--outline-gray-2) var(--fill)
  );
}
.level-input::-moz-range-track {
  height: 4px;
  border-radius: 999px;
  background: var(--outline-gray-2);
}
.level-input::-moz-range-progress {
  height: 4px;
  border-radius: 999px;
  background: var(--signal);
}
.level-input::-webkit-slider-thumb {
  width: 16px;
  height: 16px;
  margin-top: -6px;
  border: 0;
  border-radius: 50%;
  background: var(--ink-gray-9);
  appearance: none;
}
.level-input::-moz-range-thumb {
  width: 16px;
  height: 16px;
  border: 0;
  border-radius: 50%;
  background: var(--ink-gray-9);
}
.level-input:focus-visible {
  outline: 2px solid var(--outline-gray-4);
  outline-offset: 1px;
  border-radius: 6px;
}
</style>
