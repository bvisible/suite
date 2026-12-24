<script setup lang="ts">
import { useNow, useStorage } from '@vueuse/core'
import { Button, SidebarItem, SidebarSection, Tooltip } from 'frappe-ui'
import { Ellipsis } from 'lucide-vue-next'
//// Neoffice — ref: the open state of the agenda-feed modal (maintenance#1428).
import { computed, inject, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import MiniMonth from '@/apps/calendar/components/MiniMonth.vue'
//// Neoffice — the agenda as a private iCal address for Google, Outlook and Apple (maintenance#1428).
import CalendarFeedModal from '@/apps/calendar/components/Modals/CalendarFeedModal.vue'
import CalendarModal from '@/apps/calendar/components/Modals/CalendarModal.vue'
import DeleteCalendarModal from '@/apps/calendar/components/Modals/DeleteCalendarModal.vue'
import UpcomingEvents from '@/apps/calendar/components/UpcomingEvents.vue'
import { useCalendarActions } from '@/apps/calendar/composables/useCalendarActions'
import { userStore } from '@/apps/calendar/stores/user'
import { calendarsByOwner, type CalendarRow } from '@/apps/calendar/utils/calendars'
import { eventColor } from '@/apps/calendar/utils/color'
import dayjs from '@/apps/calendar/utils/dayjs'
//// Neoffice — the dates of the ERP, a group of read-only calendars of their own (maintenance#1428).
import { isErpCalendar, listedDates } from '@/apps/calendar/utils/erpDates'
import {
  MOBILE_VIEWS,
  routeDate,
  routeForView,
  viewForRoute,
  viewIcon,
  viewLabel,
  type MobileView,
} from '@/apps/calendar/utils/mobileView'
//// Neoffice — the calendars in the Neoffice menu, when it frames the area (neoffice/cockpit.ts).
import { cockpitSettingsSection, useCockpitContext } from '@/neoffice/cockpit'
import { AccountSwitcher, AreaSidebar, AreaSidebarFooter } from '@/platform/area-sidebar'
import AdaptiveDropdown from '@/platform/feedback/AdaptiveDropdown.vue'

//// Neoffice — `calendarColor`, `erpScope` and `erpScoped` are read by the Neoffice menu's list below too.
const { events, selectedEvent, isMobile, calendarColor, erpScope, erpScoped } = defineProps<{
  isMobile: boolean
  month?: number
  year?: number
  day?: number
  events?: any[]
  selectedEvent?: any
  calendarColor: (calendar: string) => string
  //// Neoffice — whose dates the sources of the ERP show, and whether the person can choose (maintenance#1428).
  erpScope?: string
  erpScoped?: boolean
}>()

const emit = defineEmits<{
  selectDate: [date: Date]
  selectEvent: [event: any, e: MouseEvent]
  //// Neoffice — the person asks for the other scope of the ERP's dates (maintenance#1428).
  toggleErpScope: []
}>()

const dotStyle = (color: string) => ({ background: eventColor(color) })

//// Neoffice — the dates of the ERP (tasks, reminders, bookings, leaves…) are calendars the server adds to the list, read-only
//// and switched like the others: listed apart, with no menu, and their switch is kept by the page (CalendarView.vue).
//// A list without a single date is left out until its first one (24.12.2026): eight of fourteen had none at a client's.
const erpDates = computed(() => listedDates(store.calendars.data))
const erpSwatch = (calendar: any) => dotStyle(calendar.palette)
const toggleErpDate = (calendar: any) => {
  calendar.visible = calendar.visible ? 0 : 1
}
const showFeed = ref(false)

const calendarGroups = computed(() => {
  //// Neoffice — the dates of the ERP are listed apart, never among the person's calendars (maintenance#1428).
  const { own, shared } = calendarsByOwner(
    (store.calendars.data ?? []).filter((calendar) => !isErpCalendar(calendar)),
    store.accountId,
  )
  return [
    { key: 'mine', label: __('My calendars'), calendars: own },
    ...(shared.length ? [{ key: 'shared', label: __('Shared calendars'), calendars: shared }] : []),
  ]
})

const collapsedSections = useStorage<string[]>('calendar-collapsed-sections', [])
const setSectionCollapsed = (key: string, collapsed: boolean) =>
  (collapsedSections.value = collapsed
    ? [...collapsedSections.value, key]
    : collapsedSections.value.filter((k) => k !== key))

const ownerName = (calendar: CalendarRow) =>
  calendar.account === store.accountId
    ? ''
    : (user.data.all_accounts.find((a) => a.id === calendar.account)?._name ?? '')

//// Neoffice — one's own calendar says how many people it is shared with, as it did before the v0.1.0 merge.
const sharedWith = (calendar: CalendarRow) => {
  const people = calendar.share_with?.length ?? 0
  if (!people) return undefined
  return people === 1 ? __('Shared with 1 person') : __('Shared with {0} people', [people])
}

const calendarLabel = (calendar: any) => {
  const match = /^(.*?)\s*\(([^()]*@[^()]*)\)$/.exec(calendar._name || '')
  return match ? { label: match[1], email: match[2] } : { label: calendar._name, email: '' }
}

const now = useNow({ interval: 30_000 })

const upcoming = computed(() => {
  const current = dayjs(now.value)
  const today = current.format('YYYY-MM-DD')
  return (events || [])
    .filter((event) => {
      if (event.status === 'Cancelled' || event.isDeclined) return false
      if (event.fromDate > today || event.toDate < today) return false
      return event.isAllDay || dayjs(`${event.toDate} ${event.toTime}`).isAfter(current)
    })
    .sort((a, b) => `${a.fromDate} ${a.fromTime}`.localeCompare(`${b.fromDate} ${b.fromTime}`))
})

const isOpen = (event: any) =>
  !!selectedEvent &&
  selectedEvent.id === event.id &&
  (selectedEvent.recurrence_id ?? '') === (event.recurrence_id ?? '')

const eventDotColor = (event: any) => eventColor(event.color)

const route = useRoute()
const router = useRouter()
const store = userStore()

const user = inject('$user')

const subtitle = computed(() => {
  const currentAccount = user.data.accounts.find((a) => a.id === store.accountId)
  if (!currentAccount || currentAccount.is_personal) return user.data.full_name
  return currentAccount._name
})

const calendarActions = useCalendarActions()
const {
  selected: selectedCalendar,
  showEdit: showCalendarModal,
  showDelete: showDeleteCalendar,
} = calendarActions

const switchAccount = (accountId: string) =>
  router.push({ name: route.name, params: { ...route.params, accountId } })

//// Neoffice — the Neoffice menu draws these entries while it frames the area, and this sidebar is not drawn then:
//// the calendars (a click shows or hides one, the gear opens its menu), the dates of the ERP, and the way to share the
//// agenda, as in the menu before the unified shell. The modals above stay here, drawn whether or not the sidebar is.
useCockpitContext('calendar', () => ({
  nav: [
    ...calendarGroups.value.map((group) => ({
      label: group.label,
      items: group.calendars.map((calendar) => ({
        label: calendarLabel(calendar).label,
        color: eventColor(calendarColor(calendar.name)),
        dim: !calendar.visible,
        //// Neoffice — the mark is also on one's own calendar once it is shared (`sharedWith`).
        shared: group.key === 'shared' || !!sharedWith(calendar),
        sharedTitle:
          group.key === 'shared'
            ? ownerName(calendar) || __('Shared calendars')
            : sharedWith(calendar),
        onGear: calendarActions.hasMenuOptions(calendar)
          ? () => calendarActions.edit(calendar)
          : undefined,
        onClick: () => calendarActions.toggleVisible(calendar),
      })),
    })),
    {
      items: [
        { label: __('New calendar'), icon: 'lucide-plus', onClick: () => calendarActions.create() },
        {
          label: __('Share your agenda'),
          icon: 'lucide-share-2',
          onClick: () => (showFeed.value = true),
        },
      ],
    },
    ...(erpDates.value.length
      ? [
          {
            label: __('Dates of Neoffice'),
            items: [
              ...erpDates.value.map((calendar) => ({
                label: calendar._name,
                color: erpSwatch(calendar).background,
                dim: !calendar.visible,
                onClick: () => toggleErpDate(calendar),
              })),
              ...(erpScoped
                ? [
                    {
                      label: erpScope === 'all' ? __('Everyone’s dates') : __('My dates'),
                      icon: erpScope === 'all' ? 'lucide-users' : 'lucide-user-check',
                      onClick: () => emit('toggleErpScope'),
                    },
                  ]
                : []),
            ],
          },
        ]
      : []),
    cockpitSettingsSection(),
  ],
  footer: null,
}))

const onCalendar = computed(
  () => route.name !== 'calendar-search' && route.name !== 'calendar-profile',
)
const currentView = computed<MobileView>(() => viewForRoute(route.name))
const isCurrentView = (view: MobileView) => onCalendar.value && view === currentView.value

const selectView = (view: MobileView) => {
  if (onCalendar.value && view === currentView.value) return
  const day = routeDate(route.params)
  router.push({
    name: routeForView(view),
    params: {
      accountId: store.accountId,
      year: String(day.year()),
      month: String(day.month() + 1),
      day: String(day.date()),
    },
    query: onCalendar.value ? route.query : {},
  })
}
</script>

<template>
  <AreaSidebar area="calendar" :title="__('Calendar')" :sheet-title="false" sheet-flush>
    <AccountSwitcher
      v-if="!isMobile"
      :accounts="user.data.accounts"
      :active-id="store.accountId"
      :label="subtitle"
      @select="switchAccount"
    />

    <template v-if="isMobile">
      <div class="grid grid-cols-4 gap-2 pt-1">
        <button
          v-for="view in MOBILE_VIEWS"
          :key="view"
          type="button"
          class="flex flex-col items-center gap-2 rounded-6 py-2 text-center"
          :class="isCurrentView(view) ? 'text-ink-gray-9' : 'text-ink-gray-7'"
          :aria-current="isCurrentView(view) ? 'true' : undefined"
          @click="selectView(view)"
        >
          <span
            class="grid size-12 place-items-center rounded-4"
            :class="
              isCurrentView(view)
                ? 'bg-surface-gray-10 text-ink-base'
                : 'bg-surface-gray-2 active:bg-surface-gray-3'
            "
          >
            <component
              :is="viewIcon(view)"
              class="size-6 shrink-0"
              :class="isCurrentView(view) ? '[stroke-width:1.75]' : '[stroke-width:1.5]'"
            />
          </span>
          <span
            class="text-sm leading-none"
            :class="isCurrentView(view) ? '!font-semibold' : '!font-medium'"
          >
            {{ viewLabel(view) }}
          </span>
        </button>
      </div>
      <div class="-mx-3 mt-3 border-t" />
      <template v-for="group in calendarGroups" :key="group.key">
        <div class="text-ink-gray-5 relative px-3 pb-1 pt-3 text-sm">
          {{ group.label }}
          <button
            v-if="group.key === 'mine'"
            type="button"
            class="text-ink-gray-5 absolute right-2 top-3 flex size-4 items-center justify-center after:absolute after:-inset-3"
            :aria-label="__('New calendar')"
            @click="calendarActions.create"
          >
            <span class="lucide-plus size-3.5" aria-hidden="true" />
          </button>
        </div>
        <div class="flex flex-col gap-0.5">
          <button
            v-for="calendar in group.calendars"
            :key="calendar.name"
            type="button"
            class="flex w-full items-center gap-3 rounded-6 px-3 py-2.5 text-base text-ink-gray-8 active:bg-surface-gray-1"
            :aria-pressed="!!calendar.visible"
            @click="calendarActions.toggleVisible(calendar)"
          >
            <span class="grid size-[18px] shrink-0 place-items-center">
              <span
                class="size-2.5 rounded-full transition-opacity"
                :class="!calendar.visible && 'opacity-30'"
                :style="dotStyle(calendarColor(calendar.name))"
              />
            </span>
            <span class="flex-1 truncate text-left" :class="!calendar.visible && 'text-ink-gray-4'">
              {{ calendarLabel(calendar).label }}
            </span>
          </button>
        </div>
      </template>
    </template>

    <div v-if="!isMobile && month != null && year != null" class="my-3">
      <MiniMonth
        :month
        :year
        :calendar-color="calendarColor"
        :selected="day != null ? new Date(year, month, day) : undefined"
        @select="(date) => emit('selectDate', date)"
      />
    </div>
    <template v-if="!isMobile">
      <div v-for="group in calendarGroups" :key="group.key" class="relative mt-4">
        <Tooltip v-if="group.key === 'mine'" :text="__('New calendar')">
          <button
            type="button"
            class="text-ink-gray-5 hover:text-ink-gray-8 absolute right-2 top-1.5 z-10 flex size-4 items-center justify-center"
            :aria-label="__('New calendar')"
            @click="calendarActions.create"
          >
            <span class="lucide-plus size-3.5" aria-hidden="true" />
          </button>
        </Tooltip>
        <SidebarSection
          :label="group.label"
          :collapsible="calendarGroups.length > 1"
          :collapsed="collapsedSections.includes(group.key)"
          class="!mt-0"
          @update:collapsed="(collapsed) => setSectionCollapsed(group.key, collapsed)"
        >
          <SidebarItem
            v-for="calendar in group.calendars"
            :key="calendar.name"
            :label="calendar._name"
            :on-click="() => calendarActions.toggleVisible(calendar)"
          >
            <template #prefix>
              <span class="grid size-4 place-items-center">
                <span
                  class="size-2.5 rounded-full transition-opacity"
                  :class="!calendar.visible && 'opacity-30'"
                  :style="dotStyle(calendarColor(calendar.name))"
                />
              </span>
            </template>
            <Tooltip :text="calendarLabel(calendar).email || ownerName(calendar)" side="right">
              <span class="truncate text-sm" :class="!calendar.visible && 'text-ink-gray-4'">
                {{ calendarLabel(calendar).label }}
              </span>
            </Tooltip>
            <template #suffix>
              <AdaptiveDropdown
                v-if="calendarActions.hasMenuOptions(calendar)"
                :options="calendarActions.menuOptions(calendar)"
                :title="calendarLabel(calendar).label"
              >
                <Button
                  variant="ghost"
                  class="!bg-transparent"
                  :aria-label="__('Calendar options')"
                  @click.stop
                >
                  <template #icon>
                    <Ellipsis
                      class="size-4 text-ink-gray-6 opacity-0 group-hover/sidebar-item:opacity-100 group-focus-within/sidebar-item:opacity-100 [@media(hover:none)]:opacity-100"
                    />
                  </template>
                </Button>
              </AdaptiveDropdown>
            </template>
          </SidebarItem>
        </SidebarSection>
      </div>
      <!-- //// Neoffice — the dates of the ERP, read-only, and the way to share the agenda (maintenance#1428). //// -->
      <div v-if="erpDates.length" class="mt-4">
        <SidebarSection :label="__('Dates of Neoffice')" :collapsible="false" class="!mt-0">
          <SidebarItem
            v-for="calendar in erpDates"
            :key="calendar.name"
            :label="calendar._name"
            :on-click="() => toggleErpDate(calendar)"
          >
            <template #prefix>
              <span class="grid size-4 place-items-center">
                <span
                  class="size-2.5 rounded-full transition-opacity"
                  :class="!calendar.visible && 'opacity-30'"
                  :style="erpSwatch(calendar)"
                />
              </span>
            </template>
            <span class="truncate text-sm" :class="!calendar.visible && 'text-ink-gray-4'">
              {{ calendar._name }}
            </span>
          </SidebarItem>
          <SidebarItem
            v-if="erpScoped"
            :label="erpScope === 'all' ? __('Everyone’s dates') : __('My dates')"
            :on-click="() => emit('toggleErpScope')"
          >
            <template #prefix>
              <span
                class="size-4"
                :class="erpScope === 'all' ? 'lucide-users' : 'lucide-user-check'"
                aria-hidden="true"
              />
            </template>
          </SidebarItem>
        </SidebarSection>
      </div>
      <div class="mt-2">
        <SidebarItem :label="__('Share your agenda')" :on-click="() => (showFeed = true)">
          <template #prefix>
            <span class="lucide-share-2 size-4" aria-hidden="true" />
          </template>
        </SidebarItem>
      </div>
    </template>

    <AreaSidebarFooter v-if="!isMobile">
      <UpcomingEvents
        :events="upcoming"
        :is-collapsed="false"
        :is-open
        :event-color="eventDotColor"
        @select="(event, e) => emit('selectEvent', event, e)"
      />
    </AreaSidebarFooter>
  </AreaSidebar>
  <CalendarModal
    v-model="showCalendarModal"
    :calendar="selectedCalendar"
    @delete="calendarActions.deleteSelected"
  />
  <DeleteCalendarModal v-model="showDeleteCalendar" :calendar="selectedCalendar" />
  <!-- //// Neoffice — the agenda as a private iCal address (maintenance#1428, suite/calendar/feed.py). //// -->
  <CalendarFeedModal v-model="showFeed" />
</template>
