<!-- //// Neoffice — added file (no upstream equivalent): who of one's colleagues sees a calendar, and what they may
     do with it. Upstream has no sharing screen; ours went away with the dialog it lived in (v0.1.0 merge) while the
     server methods stayed (suite/calendar/doctype/calendar/calendar.py). A choice applies at once. //// -->
<template>
  <section class="space-y-2">
    <p class="text-base font-medium text-ink-gray-8">{{ __('Sharing') }}</p>
    <p v-if="!colleagues || !shares" class="text-sm text-ink-gray-5">
      {{ __('Loading colleagues…') }}
    </p>
    <p v-else-if="!colleagues.length" class="text-sm text-ink-gray-5">
      {{ __('No colleague is available to share with on this server yet.') }}
    </p>
    <ul v-else class="max-h-64 space-y-2 overflow-y-auto">
      <li v-for="person in colleagues" :key="person.id" class="flex items-center gap-3">
        <Avatar :label="person.name" size="lg" />
        <div class="min-w-0 flex-1">
          <p class="truncate text-base text-ink-gray-8">{{ person.name }}</p>
          <p class="truncate text-sm text-ink-gray-5">{{ person.email }}</p>
        </div>
        <!-- The width is on a wrapper: on the control itself it is lost, and the list takes the whole row. -->
        <div class="w-48 shrink-0">
          <FormControl
            type="select"
            :options="levels"
            :model-value="levelOf(person.id)"
            :disabled="save.loading"
            @update:model-value="(level: Level) => setLevel(person.id, level)"
          />
        </div>
      </li>
    </ul>
  </section>
</template>

<script setup lang="ts">
import { Avatar, createResource, FormControl } from 'frappe-ui'
import { computed, ref } from 'vue'

import { userStore } from '@/apps/calendar/stores/user'
import { raiseToast } from '@/apps/calendar/utils'
import type { CalendarRow } from '@/apps/calendar/utils/calendars'
import { translate as __ } from '@/platform/translation'

type Level = 'none' | 'free_busy' | 'read' | 'write'
type Rights = Record<string, boolean | number>
interface Colleague {
  id: string
  name: string
  email: string
}

const { calendar } = defineProps<{ calendar: CalendarRow }>()

const store = userStore()
const METHOD = 'suite.calendar.doctype.calendar.calendar.'
// What each level gives, in the rights of the calendar protocol (JMAP).
const RIGHTS: Record<Exclude<Level, 'none'>, Rights> = {
  free_busy: { may_read_free_busy: true },
  read: { may_read_free_busy: true, may_read_items: true },
  write: { may_read_free_busy: true, may_read_items: true, may_write_all: true, may_rsvp: true },
}

const levels = computed(() => [
  { label: __('No access'), value: 'none' },
  { label: __('See availability'), value: 'free_busy' },
  { label: __('View events'), value: 'read' },
  { label: __('Edit events'), value: 'write' },
])

// Who has access today, everyone included: the server replaces the whole list at each save, so an entry that no row
// shows (a group, an account beyond the list) has to travel back as it came. Null until the server has said.
const shares = ref<Map<string, Rights> | null>(null)

const principals = createResource({
  url: `${METHOD}get_shareable_principals`,
  makeParams: () => ({ account: calendar.account }),
})
// SAFETY: `get_shareable_principals` answers a list of this shape (suite/calendar/doctype/calendar/calendar.py).
const colleagues = computed(() => principals.data as Colleague[] | null)

const current = createResource({
  url: `${METHOD}get_calendar`,
  makeParams: () => ({ account: calendar.account, id: calendar.id }),
  onSuccess: (detail: { share_with?: Array<Rights & { principal_id: string }> } | null) => {
    shares.value = new Map(
      (detail?.share_with ?? []).map(({ principal_id, ...rights }) => [
        String(principal_id),
        rights,
      ]),
    )
  },
  onError: (error: { messages?: string[] }) =>
    raiseToast(error?.messages?.[0] || __('Could not update sharing.'), 'error'),
})

const save = createResource({
  url: `${METHOD}share_calendar`,
  onSuccess: () => {
    raiseToast(__('Sharing updated.'))
    // The sidebar says which calendars are shared: it reads the list again.
    void store.calendars.refetch()
  },
  onError: (error: { messages?: string[] }) => {
    raiseToast(error?.messages?.[0] || __('Could not update sharing.'), 'error')
    current.fetch()
  },
})

function levelOf(id: string): Level {
  const rights = shares.value?.get(id)
  if (rights?.may_write_all) return 'write'
  if (rights?.may_read_items) return 'read'
  if (rights?.may_read_free_busy) return 'free_busy'
  return 'none'
}

function setLevel(id: string, level: Level) {
  const next = new Map(shares.value)
  if (level === 'none') next.delete(id)
  else next.set(id, RIGHTS[level])
  shares.value = next
  save.submit({
    account: calendar.account,
    id: calendar.id,
    share_with: [...next].map(([principal_id, rights]) => ({ principal_id, ...rights })),
  })
}

principals.fetch()
current.fetch()
</script>
