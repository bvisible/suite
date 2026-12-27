<template>
  <div class="flex flex-col gap-4">
    <Teleport defer :to="asideTo ?? 'body'" :disabled="!asideTo || !active">
      <ConflictNote v-if="!problem" :conflicts="conflicts" :dated="range.first !== range.last" />
    </Teleport>
    <Teleport defer :to="titleTo ?? 'body'" :disabled="!titleTo || !active">
      <h2
        v-if="guest"
        class="flex min-h-9 items-center break-words px-3.5 text-xl font-medium text-ink-gray-8"
      >
        {{ form.title || __('Untitled event') }}
      </h2>
      <TitleField
        v-else
        v-model="form.title"
        :label="__('Title')"
        :placeholder="suggestedTitle || __('Untitled event')"
        :autofocus="active && !touch && !editing"
      />
    </Teleport>
    <p
      v-if="guest && editing"
      class="flex items-start gap-2.5 rounded-7 bg-surface-gray-2 px-3.5 py-2.5 text-p-base text-ink-gray-7"
    >
      <span class="lucide-lock mt-0.5 size-4 shrink-0 text-ink-gray-5" aria-hidden="true" />
      {{ guestEditorNote(editing) }}
    </p>

    <template v-if="touch && subpage">
      <button
        type="button"
        class="flex h-10 items-center gap-3 rounded-7 border border-outline-gray-2 px-3.5 text-left transition-colors active:bg-surface-gray-1"
        @click="subpage.open(GUESTS)"
      >
        <span class="lucide-users size-4 shrink-0 text-ink-gray-5" aria-hidden="true" />
        <span class="min-w-0 flex-1 truncate text-base font-medium text-ink-gray-8">
          {{ GUESTS }}
        </span>
        <span v-if="shownGuests.length" class="flex -space-x-1.5">
          <Avatar
            v-for="face in guestFaces"
            :key="face.email"
            :image="face.image"
            :label="face.label"
            size="sm"
            class="ring-2 ring-[var(--surface-base,#fff)]"
          />
        </span>
        <span v-if="shownGuests.length" class="text-sm text-ink-gray-5">
          {{ shownGuests.length }}
        </span>
        <span class="lucide-chevron-right size-4 shrink-0 text-ink-gray-5" aria-hidden="true" />
      </button>
      <!-- //// Neoffice — the people the person knows, in a colleague's calendar too, here and below (upstream: `account`). -->
      <Teleport defer :to="subpage.target.value ?? 'body'" :disabled="!subpage.target.value">
        <div v-if="subpage.shown.value === GUESTS && guest" class="flex flex-col">
          <EventParticipantList :participants="shownGuests" compact dont-show-remove />
        </div>
        <!-- //// Neoffice — see `invites`, `finished` and formCalendar.ts. -->
        <ParticipantSelector
          v-else-if="subpage.shown.value === GUESTS"
          v-model="guests"
          :account="store.accountId"
          :display-participants="listed"
          :excluded-emails="store.ownEmails"
          :invitee-status="inviteeStatus"
          :placeholder="__('Add people by name or email')"
          label=""
          variant="inline"
        />
      </Teleport>
    </template>
    <SectionCard v-else icon="lucide-users" :title="GUESTS">
      <template #actions>
        <span class="w-8 shrink-0 text-center text-sm text-ink-gray-5">
          {{ (listed ?? guests).length }}
        </span>
      </template>
      <div v-if="guest" class="flex max-h-60 flex-col overflow-y-auto px-1.5 py-1.5">
        <EventParticipantList :participants="shownGuests" compact dont-show-remove />
      </div>
      <div v-else class="p-3.5">
        <!-- //// Neoffice — see `invites`, `finished` and formCalendar.ts. -->
        <ParticipantSelector
          v-model="guests"
          :account="store.accountId"
          :display-participants="listed"
          :excluded-emails="store.ownEmails"
          :invitee-status="inviteeStatus"
          :placeholder="__('Add people by name or email')"
          label=""
          compact
          class="[&>:empty]:hidden [&>:last-child]:-me-3.5 [&>:last-child]:max-h-60 [&>:last-child]:overflow-y-auto [&>:last-child]:pe-3.5"
        />
      </div>
    </SectionCard>

    <SectionCard
      v-if="!guest || keptMeet || locations.length"
      icon="lucide-globe"
      :title="__('Call and place')"
    >
      <div class="flex flex-col px-3.5 py-1.5">
        <div
          v-if="!guest || keptMeet"
          class="flex items-center gap-3"
          :class="keptMeet ? 'py-1.5' : 'h-9'"
        >
          <div class="flex min-w-0 flex-1 flex-col">
            <div class="flex items-center gap-3">
              <MeetIcon class="size-4 shrink-0 text-ink-gray-5" aria-hidden="true" />
              <span class="text-base text-ink-gray-7">{{ __('Meet video call') }}</span>
            </div>
            <div v-if="keptMeet" class="flex min-w-0 items-center gap-1 ps-7">
              <a
                :href="meetUrl"
                target="_blank"
                rel="noopener"
                class="truncate text-sm text-ink-gray-5 hover:underline"
              >
                {{ meetUrl.replace(/^https?:\/\//, '') }}
              </a>
              <button
                type="button"
                class="shrink-0 rounded-4 p-0.5 text-ink-gray-5 hover:text-ink-gray-7 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-outline-gray-3"
                :aria-label="__('Copy link')"
                @click="copyLink(meetUrl)"
              >
                <span class="lucide-copy block size-3.5" aria-hidden="true" />
              </button>
            </div>
          </div>
          <Button v-if="keptMeet" :label="__('Join')" class="shrink-0" @click="joinMeet" />
          <Switch
            v-else
            :model-value="meetOn"
            :aria-label="__('Meet video call')"
            @update:model-value="setMeet"
          />
        </div>
        <div v-if="meetOn && !editing" class="flex h-9 items-center gap-3">
          <span class="lucide-link-2 size-4 shrink-0 text-ink-gray-5" aria-hidden="true" />
          <span class="flex-1 text-base text-ink-gray-7">{{ __('Link') }}</span>
          <div class="-me-2 flex min-w-0 shrink">
            <MeetRoomPicker
              :label="meetAddress(meetUrl) || __('New for this event')"
              :url="meetUrl"
              :rooms="meetRooms"
              @pick="pickRoom"
            />
          </div>
        </div>
        <template v-if="guest">
          <div
            v-for="(place, i) in locations"
            :key="i"
            class="flex min-h-9 items-center gap-3 py-1.5"
          >
            <span
              :class="[i === 0 && 'lucide-map-pin', 'size-4 shrink-0 text-ink-gray-5']"
              aria-hidden="true"
            />
            <span class="min-w-0 break-words text-base text-ink-gray-8">{{ place }}</span>
          </div>
        </template>
        <EventLocations v-else v-model="locations" />
      </div>
    </SectionCard>

    <SectionCard
      icon="lucide-sliders-horizontal"
      :title="guest ? __('Your settings') : __('Options')"
    >
      <dl class="flex flex-col px-3.5 py-1.5">
        <CalendarRow v-if="calendarOptions.length" v-model="calendar" :options="calendarOptions" />
        <div v-for="row in OPTION_ROWS" :key="row.label" class="flex h-9 items-center gap-3">
          <span :class="[row.icon, 'size-4 shrink-0 text-ink-gray-5']" aria-hidden="true" />
          <dt class="flex-1 whitespace-nowrap text-base text-ink-gray-7">{{ row.label }}</dt>
          <dd class="-me-[9px] flex min-w-0 shrink items-center">
            <FormSelect
              :model-value="row.value.value"
              variant="ghost"
              :options="row.options.value"
              :aria-label="row.label"
              class="w-auto min-w-0"
              @update:model-value="row.set"
            />
          </dd>
        </div>
        <EventAlerts v-model="alerts" :is-all-day="when.isAllDay" :start-date="range.first" />
      </dl>
    </SectionCard>

    <SectionCard
      v-if="!guest || form.description"
      icon="lucide-align-left"
      :title="__('Description')"
    >
      <div v-if="guest" class="px-3.5 py-2.5 text-p-base text-ink-gray-8">
        <EventDescription :text="form.description" />
      </div>
      <div v-else class="px-1.5 py-1">
        <Textarea
          v-model="form.description"
          variant="ghost"
          :aria-label="__('Description')"
          :placeholder="__('Add notes, links or an agenda')"
          :rows="3"
        />
      </div>
    </SectionCard>

    <FormFooter
      :to="footerTo"
      :active
      :touch
      :label="saveLabel"
      :touch-label="saveLabel === SEND_INVITES ? __('Send') : saveLabel"
      :disabled="problem || noIdentity || unchanged"
      :loading="busy === 'send'"
      :hint="noIdentity ? NO_IDENTITY : ''"
      @submit="save(false)"
    >
      <Button
        v-if="!guest && (!editing || editing.isDraft)"
        variant="subtle"
        :label="__('Save draft')"
        :disabled="problem || noIdentity || unchanged"
        :loading="busy === 'draft'"
        @click="save(true)"
      />
    </FormFooter>
    <template v-if="updating">
      <RecurringScopeModal
        v-model="updating.askScope.value"
        v-bind="updating.scopeModal.value"
        @confirm="updating.pickScope"
      />
      <AdaptiveDialog
        v-model:open="updating.askNotify.value"
        v-bind="updating.NOTIFY_MODAL"
        :actions="notifyActions(updating.submit, isMobile)"
      />
    </template>
  </div>
</template>

<script setup lang="ts">
import { Avatar, Button, Switch, Textarea, toast } from 'frappe-ui'
import { computed, inject, reactive, ref } from 'vue'

import { api, useMutation } from '@/api'
import ConflictNote from '@/apps/calendar/components/ConflictNote.vue'
import CalendarRow from '@/apps/calendar/components/DatesFirst/CalendarRow.vue'
import EventAlerts from '@/apps/calendar/components/DatesFirst/EventAlerts.vue'
import EventLocations from '@/apps/calendar/components/DatesFirst/EventLocations.vue'
import { useFormCalendar } from '@/apps/calendar/components/DatesFirst/formCalendar'
import FormFooter from '@/apps/calendar/components/DatesFirst/FormFooter.vue'
import FormSelect from '@/apps/calendar/components/DatesFirst/FormSelect.vue'
import type { When } from '@/apps/calendar/components/DatesFirst/kinds'
import { FORM_SUBPAGE } from '@/apps/calendar/components/DatesFirst/subpage'
import TitleField from '@/apps/calendar/components/DatesFirst/TitleField.vue'
import {
  useEventUpdate,
  type EditedEvent,
} from '@/apps/calendar/components/DatesFirst/useEventUpdate'
import EventDescription from '@/apps/calendar/components/EventDescription.vue'
import EventParticipantList from '@/apps/calendar/components/EventParticipantList.vue'
import MeetRoomPicker from '@/apps/calendar/components/MeetRoomPicker.vue'
import RecurringScopeModal from '@/apps/calendar/components/Modals/RecurringScopeModal.vue'
import ParticipantSelector from '@/apps/calendar/components/ParticipantSelector.vue'
import SectionCard from '@/apps/calendar/components/SectionCard.vue'
import { useAvailability, useInviteeStatus } from '@/apps/calendar/composables/useAvailability'
import { useCalendarActions } from '@/apps/calendar/composables/useCalendarActions' //// Neoffice — see `finished`.
import { createdId, useDraftSaved } from '@/apps/calendar/composables/useDraftSaved'
import { useEventMeet } from '@/apps/calendar/composables/useEventMeet'
import { useGuestCopy } from '@/apps/calendar/composables/useGuestCopy'
import { userStore } from '@/apps/calendar/stores/user'
import { defaultFreeBusy, formSpan } from '@/apps/calendar/utils/availability'
import { isKeptInNeoffice } from '@/apps/calendar/utils/calendars' //// Neoffice — see `invites`.
import { endsBeforeStart, type DayRange } from '@/apps/calendar/utils/dayRange'
import { VISIBILITY_OPTIONS } from '@/apps/calendar/utils/eventOptions'
import {
  defaultAlert,
  formEventFields,
  parseAlert,
  type EventForm,
  type FormAlert,
  type FormParticipant,
} from '@/apps/calendar/utils/eventWrite'
import { guestEditorNote } from '@/apps/calendar/utils/guestCopy'
import {
  draftGuests,
  newEventForm,
  organizerSeat,
  pairTitle,
  seatOrganizer,
  withoutReader,
  type CreatedEvent,
  type NewEventDraft,
} from '@/apps/calendar/utils/newEventDraft'
import { notifyActions } from '@/apps/calendar/utils/notifyActions'
import { MeetIcon } from '@/apps/meet'
import { confirm, copyLink, refusalText } from '@/platform/feedback'
import AdaptiveDialog from '@/platform/feedback/AdaptiveDialog.vue'
import { useScreenSize } from '@/platform/phone-width'
import { translate as __ } from '@/platform/translation'

const {
  range,
  when,
  touch = false,
  footerTo = null,
  asideTo = null,
  titleTo = null,
  active = true,
  editing = null,
  draft,
  askBeforeLeaving,
  createdAction,
} = defineProps<{
  range: DayRange
  when: When
  touch?: boolean
  footerTo?: HTMLElement | null
  asideTo?: HTMLElement | null
  titleTo?: HTMLElement | null
  active?: boolean
  editing?: EditedEvent | null
  draft?: NewEventDraft
  askBeforeLeaving?: boolean
  createdAction?: (created: CreatedEvent) => { label: string; onClick: () => void }
}>()
const emit = defineEmits<{ saved: []; created: [event: CreatedEvent] }>()

const SEND_INVITES = __('Send invites')
const saveLabel = computed(() => {
  if (editing && !editing.isDraft) return __('Save')
  //// Neoffice — see `invites`, `finished` and formCalendar.ts.
  if (invites.value) return SEND_INVITES
  return editing ? __('Publish') : __('Create')
})

const store = userStore()
//// Neoffice — the calendar goes with its account, and is chosen first: see formCalendar.ts.
const {
  calendar,
  options: calendarOptions,
  calendarId,
  accountId,
} = useFormCalendar(
  () => editing?.account ?? store.accountId,
  draft?.calendar,
  () => !editing,
)
const account = computed(() => editing?.account ?? accountId.value)
const organisedElsewhere = useGuestCopy()
const guest = computed(() => !!editing && organisedElsewhere(editing))
const form = reactive({ title: '', description: '', privacy: 'Public' })
const guests = ref<FormParticipant[]>([])
//// Neoffice — a calendar kept in Neoffice sends no invitation (maintenance#1387): the button does not say it does.
const invites = computed(() => guests.value.length > 0 && !isKeptInNeoffice(account.value))

//// Neoffice — a context: the bare word is the till's, where it counts the people at a table (« Convives »).
const GUESTS = __('Guests', null, 'Calendar event')
const subpage = inject(FORM_SUBPAGE, null)
const shownGuests = computed(() => listed.value ?? guests.value)
const guestFaces = computed(() =>
  shownGuests.value.slice(0, 3).map((person) => ({
    email: person.email,
    image: typeof person.user_image === 'string' ? person.user_image : undefined,
    label: typeof person._name === 'string' && person._name ? person._name : person.email,
  })),
)

const times = computed(() => ({
  isAllDay: when.isAllDay,
  startDate: range.first,
  endDate: range.last,
  startTime: when.startTime,
  endTime: when.endTime,
}))
const problem = computed(() => endsBeforeStart(range, when))

const identity = computed(() => store.organizerIdentity)
if (draft) {
  form.title = draft.title ?? ''
  guests.value = withoutReader(draftGuests(draft), store.ownEmails)
}
const noIdentity = computed(() => !editing && !identity.value)
const NO_IDENTITY = __(
  "No identity to organize the event. Add a participant identity in Calendar Settings whose email is also one of the account's mail identities.",
)

const { conflicts } = useAvailability({
  span: () => formSpan(times.value),
  //// Neoffice — whether the person is free is said of their own calendars, also for an event in a colleague's.
  account: () => store.accountId,
  uid: () => editing?.uid,
})
const inviteeStatus = useInviteeStatus({
  span: () => formSpan(times.value),
  account: () => store.accountId, //// Neoffice — as above.
  uid: () => editing?.uid,
  emails: () => guests.value.map((guest) => guest.email),
  ownEmails: () => (store.participantIdentities.data ?? []).map((own) => own.email),
})

const {
  rooms: meetRooms,
  meetLink,
  addMeetLink,
  minted,
  mintMeetLink,
  meetUrl,
  meetOn,
  setMeet,
  pickRoom,
  newEventLink,
} = useEventMeet({
  account: () => account.value,
  title: () => form.title,
  remembered: () => !editing,
  initial: draft?.meet,
  invited: editing ? undefined : () => guests.value.length > 0,
})
const locations = ref<string[]>([])

const meetAddress = (url: string) => url.match(/\/meet\/[^/?#]+/)?.[0].slice(1)

const chosenAlerts = ref<FormAlert[] | null>(null)
const followsDefaults = ref(false)
const alerts = computed({
  get: () => chosenAlerts.value ?? [defaultAlert(when.isAllDay, range.first)],
  set: (picked: FormAlert[]) => {
    chosenAlerts.value = picked
    followsDefaults.value = false
  },
})

const AVAILABILITY_OPTIONS = [
  { label: __('Busy'), value: 'Busy' },
  { label: __('Free'), value: 'Free' },
]
const chosenFreeBusy = ref<string | null>(null)
const freeBusy = computed(() => chosenFreeBusy.value ?? defaultFreeBusy(when.isAllDay))

const OPTION_ROWS = [
  {
    icon: 'lucide-briefcase',
    label: __('Availability'),
    value: freeBusy,
    options: computed(() => AVAILABILITY_OPTIONS),
    set: (value: unknown) => (chosenFreeBusy.value = String(value)),
  },
  {
    icon: 'lucide-eye',
    label: __('Visibility'),
    value: computed(() => form.privacy),
    options: computed(() => VISIBILITY_OPTIONS),
    set: (value: unknown) => (form.privacy = String(value)),
  },
]

//// Neoffice — see `invites`, `finished` and formCalendar.ts.
const suggestedTitle = computed(() =>
  editing || !identity.value
    ? ''
    : pairTitle(organizerSeat(identity.value, store.userResource.data), guests.value),
)

const eventForm = (): EventForm =>
  editing
    ? editedForm(editing)
    : newEventForm({
        times: times.value,
        title: form.title,
        organizer: identity.value,
        user: store.userResource.data,
        calendarId: calendarId.value,
        guests: guests.value,
        locations: locations.value,
        meeting: newEventLink(),
        alerts: alerts.value,
        freeBusy: freeBusy.value,
        privacy: form.privacy,
        description: form.description,
        recurrence_rule: when.recurrence_rule,
      })

const create = useMutation(api.calendar.events.create, { silent: true })
const saving = ref<'draft' | 'send' | null>(null)

const sameEmail = (a?: string, b?: string) => !!a && a.toLowerCase() === b?.toLowerCase()
const editedForm = (event: EditedEvent): EventForm => {
  const organizer = event.participants?.find((person) =>
    sameEmail(person.email, event.organizer),
  ) ?? { email: event.organizer ?? '' }
  const seated = event.organizer && (guests.value.length || event.participants?.length)
  return {
    ...times.value,
    title: form.title.trim(),
    organizer: event.organizer,
    calendar_ids: calendarId.value ? [calendarId.value] : [],
    recurrence_rule: when.recurrence_rule,
    privacy: form.privacy,
    free_busy_status: freeBusy.value,
    description: form.description,
    locations: locations.value.map((place) => place.trim()).filter(Boolean),
    links: [
      ...(event.links ?? []),
      ...(addMeetLink.value && minted.value
        ? [{ href: minted.value, content_type: 'text/html' }]
        : []),
    ],
    participants: seated ? seatOrganizer(guests.value, organizer) : guests.value,
    alerts: alerts.value,
    followsDefaults: followsDefaults.value,
  }
}
const meetIn = (event: EditedEvent) =>
  (event.links ?? [])
    .map((link) => link.href)
    .find((href): href is string => typeof href === 'string' && href.includes('/meet/')) ??
  event.description?.match(/https?:\/\/\S+\/meet\/[a-zA-Z0-9-]+|\/meet\/[a-zA-Z0-9-]+/)?.[0] ??
  null
if (editing) {
  form.title = editing.title ?? ''
  form.description = editing.description ?? ''
  form.privacy = editing.privacy || 'Public'
  guests.value = (editing.participants ?? []).filter(
    (person) => !sameEmail(person.email, editing.organizer),
  )
  locations.value = (editing.locations ?? []).flatMap((place) => place._name || [])
  meetLink.value = meetIn(editing)
  chosenAlerts.value = (editing.alerts ?? []).map(parseAlert)
  followsDefaults.value = !!editing.use_default_alerts && !editing.alerts?.length
  chosenFreeBusy.value = editing.free_busy_status || null
  const id = editing.calendars?.[0]?.calendar_id
  if (id) calendar.value = `${editing.account}|${id}`
}
const joinMeet = () => {
  if (meetUrl.value) window.open(meetUrl.value, '_blank', 'noopener')
}
const keptMeet = !!editing && !!meetUrl.value
const original =
  editing && formEventFields(editedForm(editing), { occurrence: editing, scope: 'series' })
const updating =
  editing && original
    ? useEventUpdate({
        edited: editing,
        fields: (scope) => formEventFields(editedForm(editing), { occurrence: editing, scope }),
        original: () => original,
        extraChange: () => addMeetLink.value,
        prepare: mintMeetLink,
        //// Neoffice — see `invites`, `finished` and formCalendar.ts.
        onSaved: () => finished(),
        guest: () => guest.value,
      })
    : null
const busy = computed(() => updating?.saving.value ?? saving.value)
const unchanged = computed(() => !!updating && !updating.dirty.value && !editing?.isDraft)
const { isMobile } = useScreenSize()
//// Neoffice — what was saved in a hidden calendar is seen: the page said « created » and the event appeared nowhere.
const { showWritten } = useCalendarActions()
const finished = () => {
  void showWritten(calendar.value)
  emit('saved')
}

const content = () =>
  JSON.stringify([
    form.title.trim(),
    guests.value.map((guest) => guest.email),
    form.description.trim(),
    locations.value.map((place) => place.trim()).filter(Boolean),
    addMeetLink.value,
  ])
const pristine = content()
const written = computed(() => (updating ? updating.dirty.value : content() !== pristine))
const draftSaved = useDraftSaved(() => emit('saved'))
const organizerRow = computed<FormParticipant | null>(() => {
  if (editing) {
    const email = editing.organizer
    if (!email) return null
    const seat = editing.participants?.find((person) => sameEmail(person.email, email))
    return { ...(seat ?? { email }), isOrganizer: true }
  }
  const mine = identity.value
  return mine ? { ...organizerSeat(mine, store.userResource.data), isOrganizer: true } : null
})
const listed = computed(() => {
  const organizer = organizerRow.value
  const others =
    !!editing?.organizer && !store.ownEmails.some((own) => sameEmail(own, editing.organizer))
  return organizer && (guests.value.length || others) ? [organizer, ...guests.value] : undefined
})

async function leave(): Promise<boolean> {
  if (saving.value || updating?.saving.value) return false
  if (!written.value) return true
  const keepable =
    !askBeforeLeaving && !problem.value && (editing ? !!editing.isDraft : !!identity.value)
  if (!keepable)
    return confirm({
      title: __('Discard changes?'),
      message: editing
        ? __('Your unsaved edits to this event will be lost.')
        : __('This event has not been saved and will be lost'),
      confirmLabel: __('Discard'),
      cancelLabel: __('Keep editing'),
      destructive: true,
    })
  await save(true, { discardable: true })
  return false
}
const held = computed(() => busy.value || written.value)
defineExpose({ leave, held })

async function save(asDraft: boolean, { discardable = false } = {}) {
  if (problem.value || saving.value) return
  if (updating) return updating.save(asDraft)
  saving.value = asDraft ? 'draft' : 'send'
  const sending = (async () => {
    await mintMeetLink()
    return create.run({
      account: account.value,
      ...formEventFields(eventForm(), { scope: 'series' }),
      draft: asDraft,
      send_scheduling_messages: !asDraft && invites.value, //// Neoffice — see `invites`.
    })
  })()
  const owner = account.value
  const made = (result: unknown): CreatedEvent => ({
    id: createdId(result),
    account: owner,
    date: range.first,
  })
  const created = asDraft ? __('Draft saved') : __('Event created')
  if (discardable) void draftSaved(owner, sending)
  else
    toast.promise(sending, {
      loading: asDraft ? __('Saving draft…') : __('Creating event…'),
      success:
        !asDraft && createdAction
          ? (result: unknown) => ({ message: created, action: createdAction(made(result)) })
          : created,
      error: (error: unknown) => refusalText(error, __('Could not save the event')),
    })
  const saved = await sending.then(
    (result) => ({ result }),
    () => null,
  )
  saving.value = null
  if (!saved) return
  if (!asDraft) emit('created', made(saved.result))
  //// Neoffice — see `invites`, `finished` and formCalendar.ts.
  finished()
}
</script>
