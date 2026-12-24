<!-- //// Neoffice — added file (no upstream equivalent): who a calendar is shared with, and whether they read it or modify
     it. Upstream has no sharing screen. One window for a calendar kept in Neoffice (suite/calendar/shares.py) and for
     one of a mail account; nothing changes before the button in ink. //// -->
<template>
  <AdaptiveDialog v-model:open="show" :title="__('Share {0}', [calendar?._name ?? ''])" :actions>
    <template #title>
      <p class="mb-1 text-xs-medium uppercase tracking-wider text-ink-gray-5">{{ __('Share') }}</p>
      <h3 class="neo-cal-title truncate text-ink-gray-9">{{ calendar?._name }}</h3>
    </template>
    <template #default>
      <p v-if="failed" class="text-p-base text-ink-red-7" role="alert">{{ failed }}</p>
      <p v-else-if="!colleagues || !people" class="text-p-base text-ink-gray-5">
        {{ __('Loading colleagues…') }}
      </p>
      <p v-else-if="!colleagues.length && !people.length" class="text-p-base text-ink-gray-5">
        {{ __('No colleague is available to share with on this server yet.') }}
      </p>
      <template v-else>
        <Combobox
          :key="people.length"
          class="w-full"
          size="lg"
          variant="outline"
          open-on-click
          :options="toAdd"
          :placeholder="__('Add a colleague')"
          :empty-text="__('No colleague by that name')"
          @update:model-value="add"
        >
          <template #prefix><span class="lucide-search size-4 text-ink-gray-5" /></template>
          <template #suffix><span /></template>
          <template #item-prefix="{ item }"><Avatar :label="item.label" size="md" /></template>
        </Combobox>
        <ul class="mt-3 divide-y divide-outline-gray-1">
          <li v-for="person in people" :key="person.id" class="flex items-center gap-3 py-2.5">
            <Avatar :label="person.name" size="lg" />
            <div class="min-w-0 flex-1">
              <p class="truncate text-base text-ink-gray-8">{{ person.name }}</p>
              <p v-if="!person.level" class="truncate text-sm text-ink-gray-5">
                {{ __('Sees only when you are busy') }}
              </p>
            </div>
            <div
              class="flex shrink-0 overflow-hidden rounded-4 border border-outline-gray-2"
              role="radiogroup"
              :aria-label="person.name"
            >
              <button
                v-for="choice in LEVELS"
                :key="choice.level"
                type="button"
                role="radio"
                class="h-7 px-2.5 text-base-medium max-sm:h-9 max-sm:px-3"
                :class="
                  person.level === choice.level
                    ? 'bg-surface-gray-10 text-ink-base'
                    : 'text-ink-gray-6 hover:bg-surface-gray-2'
                "
                :aria-checked="person.level === choice.level"
                @click="setLevel(person.id, choice.level)"
              >
                {{ choice.label }}
              </button>
            </div>
            <Button
              variant="ghost"
              icon="lucide-x"
              :label="__('Remove {0}', [person.name], 'Calendars')"
              @click="remove(person.id)"
            />
          </li>
        </ul>
      </template>
    </template>
  </AdaptiveDialog>
</template>

<script setup lang="ts">
import { Avatar, Button, Combobox, frappeRequest, type DialogAction } from 'frappe-ui'
import { computed, ref, watch } from 'vue'

import '@/apps/calendar/neodeskLook.css' //// The title in Forum, also from another app's settings.

import { userStore } from '@/apps/calendar/stores/user'
import { raiseToast } from '@/apps/calendar/utils'
import type { CalendarRow } from '@/apps/calendar/utils/calendars'
import AdaptiveDialog from '@/platform/feedback/AdaptiveDialog.vue'
import { translate as __ } from '@/platform/translation'

type Level = 'read' | 'write'
type Rights = Record<string, unknown>
interface Colleague {
  id: string
  name: string
  email: string
}
interface Person {
  id: string
  name: string
  //// Empty for somebody who sees when the owner is busy and nothing else, given that by another application.
  level?: Level
}

const show = defineModel<boolean>()
const { calendar } = defineProps<{ calendar?: CalendarRow }>()
const store = userStore()

const METHOD = 'suite.calendar.doctype.calendar.calendar.'
//// What each level gives, in the rights of the calendar protocol (JMAP).
const RIGHTS: Record<Level, Rights> = {
  read: { may_read_free_busy: true, may_read_items: true },
  write: { may_read_free_busy: true, may_read_items: true, may_write_all: true, may_rsvp: true },
}
const LEVELS: { level: Level; label: string }[] = [
  { level: 'read', label: __('See', null, 'Calendars') },
  { level: 'write', label: __('Modify', null, 'Calendars') },
]

const colleagues = ref<Colleague[]>()
//// Everyone who has it, with their rights as they came: the server replaces the whole list at once, so what this window
//// does not draw (a right given by another application, a group) goes back as it was.
const rights = ref<Map<string, Rights>>()
const before = ref('')
const failed = ref('')

const ask = (method: string, params: Rights) => frappeRequest({ url: `${METHOD}${method}`, params })
const messageOf = (error: unknown) =>
  //// SAFETY: read with ?. only; frappe-ui puts the server's own words in `messages`.
  (error as { messages?: string[] } | undefined)?.messages?.[0] || __('Could not update sharing.')
const written = () => JSON.stringify([...(rights.value ?? [])])

const load = async (opened: CalendarRow) => {
  colleagues.value = rights.value = undefined
  failed.value = ''
  try {
    const [offered, detail] = await Promise.all([
      ask('get_shareable_principals', { account: opened.account }),
      ask('get_calendar', { account: opened.account, id: opened.id }),
    ])
    if (calendar?.name !== opened.name) return
    //// SAFETY: what get_shareable_principals returns (suite/calendar/doctype/calendar/calendar.py).
    colleagues.value = offered as Colleague[]
    //// SAFETY: what get_calendar returns, same file.
    const given = (detail as { share_with?: Array<Rights & { principal_id: string }> })?.share_with
    rights.value = new Map((given ?? []).map(({ principal_id, ...has }) => [principal_id, has]))
    before.value = written()
  } catch (error) {
    failed.value = messageOf(error)
  }
}
watch(
  show,
  (open) => {
    if (open && calendar) void load(calendar)
  },
  { immediate: true },
)

const levelOf = (has: Rights): Level | undefined => {
  if (has.may_write_all) return 'write'
  return has.may_read_items ? 'read' : undefined
}
const people = computed<Person[] | undefined>(
  () =>
    rights.value &&
    [...rights.value].map(([id, has]) => ({
      id,
      name: colleagues.value?.find((person) => person.id === id)?.name || String(has._name || id),
      level: levelOf(has),
    })),
)
const toAdd = computed(() =>
  (colleagues.value ?? [])
    .filter((person) => !rights.value?.has(person.id))
    .map(({ id, name, email }) => ({
      value: id,
      label: name,
      description: email === name ? undefined : email,
    })),
)

const change = (edit: (next: Map<string, Rights>) => void) => {
  const next = new Map(rights.value)
  edit(next)
  rights.value = next
}
const setLevel = (id: string, level: Level) => change((next) => next.set(id, RIGHTS[level]))
const remove = (id: string) => change((next) => next.delete(id))
const add = (id: unknown) => {
  if (id) setLevel(String(id), 'read')
}

const save = async () => {
  if (!calendar || !rights.value) return
  try {
    await ask('share_calendar', {
      account: calendar.account,
      id: calendar.id,
      share_with: [...rights.value].map(([principal_id, has]) => ({ principal_id, ...has })),
    })
  } catch (error) {
    raiseToast(messageOf(error), 'error')
    return
  }
  show.value = false
  raiseToast(__('Sharing updated.'))
  //// The menu and the settings say who has a calendar: they read the list again.
  void store.calendars.refetch()
}

const actions = computed<DialogAction[]>(() => [
  { label: __('Cancel'), variant: 'outline', onClick: ({ close }) => close() },
  {
    label: before.value === '[]' || !before.value ? __('Share') : __('Save'),
    variant: 'solid',
    disabled: !rights.value || written() === before.value,
    onClick: save,
  },
])
</script>
