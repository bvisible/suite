import { defineComponent, h, type Component } from 'vue'

import { useDevicePush } from '@/platform/pwa'
import { useSession } from '@/platform/session'
import { translate as __ } from '@/platform/translation'

type BodyModule = { default: Component }

function scoped(load: () => Promise<BodyModule>) {
  return async (): Promise<Component> => {
    const [{ default: Body }, { default: Scope }] = await Promise.all([
      load(),
      import('@/apps/calendar/components/Settings/CalendarSettingsScope.vue'),
    ])
    return defineComponent({
      name: 'CalendarSettingsTab',
      setup: () => () => h(Scope, null, { default: () => h(Body) }),
    })
  }
}

//// Neoffice — `calendar`, where upstream asks for a mailbox of the mail server (`jmap`): a desk user without one has a
//// calendar too, kept in Neoffice (maintenance#1387), and had no settings at all for it (24.12.2026). What only the mail
//// server does keeps upstream's condition.
const onMailServer = () => useSession().capabilities.value.jmap

export const calendarSettings = {
  //// Neoffice — the group of three pages, for whoever has a calendar (see above).
  label: () => __('Calendars'),
  area: 'calendar',
  condition: () => useSession().capabilities.value.calendar,
  tabs: [
    {
      id: 'calendar.calendars',
      //// Neoffice — the page the gear of the menu opens.
      label: () => __('My calendars'),
      icon: 'lucide-calendar-days',
      body: scoped(() => import('@/apps/calendar/components/Settings/CalendarsSettings.vue')),
      sections: [
        { id: 'my-calendars', label: () => __('My calendars') },
        { id: 'shared-calendars', label: () => __('Shared calendars') },
      ],
    },
    //// Neoffice — the calendars of Google, Outlook and Apple, and the dates of Neoffice (maintenance#1428).
    {
      id: 'calendar.outside',
      label: () => __('Google, Outlook, Apple'),
      icon: 'lucide-globe',
      keywords: () => __('iCal, Gmail, iPhone, address, subscribe'),
      body: scoped(
        () => import('@/apps/calendar/components/Settings/OutsideCalendarsSettings.vue'),
      ),
    },
    {
      id: 'calendar.dates',
      label: () => __('Dates of Neoffice'),
      icon: 'lucide-list-checks',
      keywords: () => __('tasks, leaves, bookings, birthdays'),
      body: scoped(() => import('@/apps/calendar/components/Settings/NeofficeDatesSettings.vue')),
    },
    {
      id: 'calendar.invite-addresses',
      //// Neoffice — see onMailServer.
      condition: onMailServer,
      label: () => __('Invite addresses'),
      icon: 'lucide-at-sign',
      description: () => __('The addresses you organize and attend events as.'),
      body: scoped(
        () => import('@/apps/calendar/components/Settings/ParticipantIdentitySettings.vue'),
      ),
    },
    {
      id: 'calendar.notifications',
      label: () => __('Notifications'),
      icon: 'lucide-bell',
      onPhone: false,
      condition: () => useDevicePush().available.value,
      body: scoped(() => import('@/apps/calendar/components/Settings/NotificationSettings.vue')),
      sections: [
        {
          id: 'this-device',
          label: () => __('Notifications on this device'),
          keywords: () => __('push, alerts, reminders'),
        },
      ],
    },
    {
      id: 'calendar.advanced',
      //// Neoffice — see onMailServer.
      condition: onMailServer,
      label: () => __('Advanced'),
      icon: 'lucide-wrench',
      onPhone: false,
      body: scoped(() => import('@/apps/calendar/components/Settings/AdvancedSettings.vue')),
      sections: [
        {
          id: 'import',
          label: () => __('Import'),
          description: () => __('Bring events in from a file.'),
        },
        {
          id: 'export',
          label: () => __('Export'),
          description: () => __('Download a copy of your events.'),
          keywords: () => __('download, backup'),
        },
        {
          id: 'client-setup',
          label: () => __('Calendar client setup'),
          description: () => __('Server details for apps such as Thunderbird or Apple Calendar.'),
          keywords: () => __('CalDAV'),
        },
      ],
    },
  ],
} as const
