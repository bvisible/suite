<template>
  <div
    class="pointer-events-none w-full overflow-hidden shrink-0 transition-[height,margin] duration-500 ease-in-out"
    :class="isVisible ? 'h-[3.75rem]' : 'h-0'"
  >
    <div
      class="grid h-full w-full grid-cols-[1fr_auto_1fr] items-end px-4 transition-transform duration-500 ease-in-out pb-2"
      :class="isVisible ? 'translate-y-0' : 'translate-y-full'"
    >
      <!-- //// Neoffice — i18n: text a person reads goes through __() (#1316) -->
      <div
        class="col-start-2 flex items-center gap-1.5 pointer-events-auto transition-all duration-500 px-2 py-1"
        role="toolbar"
        :aria-label="__('Meeting controls')"
        @mouseenter="onPointerEnter"
        @mouseleave="onPointerLeave"
        @focusin="onFocusIn"
        @focusout="onFocusOut"
      >
        <ToolbarButton
          :variant="isMicOn ? 'default' : 'muted'"
          :show-tooltip="isVisible"
          :title="__('Toggle audio ({0})', [$platform === 'mac' ? '⌘+D' : 'Ctrl+D'])"
          @click="$emit('toggle-microphone')"
        >
          <MeetMicIcon v-if="isMicOn" />
          <MeetMicOffIcon v-else />
        </ToolbarButton>

        <ToolbarButton
          :variant="isCameraOn ? 'default' : 'muted'"
          :show-tooltip="isVisible"
          :title="__('Toggle video ({0})', [$platform === 'mac' ? '⌘+E' : 'Ctrl+E'])"
          @click="$emit('toggle-camera')"
        >
          <MeetCameraIcon v-if="isCameraOn" />
          <MeetCameraOffIcon v-else />
        </ToolbarButton>

        <Dropdown
          v-if="presentOptions.length > 1"
          v-model:open="isPresentOpen"
          :options="presentOptions"
        >
          <ToolbarButton
            :variant="isScreenSharing ? 'muted' : 'default'"
            :show-tooltip="isVisible"
            :title="__('Present')"
          >
            <MeetPresentPauseIcon v-if="isScreenSharing" />
            <MeetPresentIcon v-else />
          </ToolbarButton>
        </Dropdown>
        <ToolbarButton
          v-else-if="canShareDocument && !canScreenShare()"
          :show-tooltip="isVisible"
          :title="__('Share a file')"
          @click="$emit('share-document')"
        >
          <MeetPresentIcon />
        </ToolbarButton>
        <ToolbarButton
          v-else-if="canScreenShare()"
          :variant="isScreenSharing ? 'muted' : 'default'"
          :show-tooltip="isVisible"
          :title="__('Toggle screen share')"
          @click="$emit('toggle-screen-share')"
        >
          <MeetPresentPauseIcon v-if="isScreenSharing" />
          <MeetPresentIcon v-else />
        </ToolbarButton>

        <!-- //// Neoffice — our central SFU's call path, which upstream removed (de20a16cc0): manifest, « Meet on our own SFU ». -->
        <ToolbarButton
          v-if="!mediaOnly || mediaActivityEnabled"
          :variant="isHandRaised ? 'muted' : 'default'"
          :show-tooltip="isVisible"
          :title="__('Raise hand')"
          @click="$emit('toggle-raise-hand')"
        >
          <MeetHandIcon />
        </ToolbarButton>

        <!-- //// Neoffice — our central SFU's call path, which upstream removed (de20a16cc0): manifest, « Meet on our own SFU ». -->
        <ReactionPicker
          v-if="!mediaOnly || mediaActivityEnabled"
          :is-open="isReactionPickerOpen"
          @select="handleReactionSelect"
          @update:open="updateReactionPickerOpen"
        >
          <template #trigger>
            <!-- //// Neoffice — i18n: text a person reads goes through __() (#1316) -->
            <ToolbarButton :show-tooltip="isVisible" :title="__('Reactions')" @click="() => {}">
              <MeetSmileIcon />
            </ToolbarButton>
          </template>
        </ReactionPicker>
        <!-- //// Neoffice — the host's button for the notes of the call (a "séance"): offered only when the
				     instance and the call server can take them, and it ends them while they run -->
        <ToolbarButton
          v-if="canTakeNotes"
          :active="notesActive"
          :show-tooltip="isVisible"
          :title="notesActive ? __('End the notes') : __('Take notes')"
          :disabled="notesBusy"
          data-testid="toolbar-notes"
          @click="$emit('manage-notes')"
        >
          <span class="lucide-notebook-pen size-5" aria-hidden="true" />
        </ToolbarButton>

        <!-- //// Neoffice — ref: the focus comes back to its button when the pill of the translation goes away -->
        <div ref="moreMenu" class="relative">
          <Dropdown v-model:open="isMoreOpen" :options="moreOptions">
            <template #default>
              <Button
                size="lg"
                variant="ghost"
                :label="__('More options')"
                :tooltip="isVisible && !isMoreTooltipMuted ? __('More options') : undefined"
                @pointerleave="isMoreTooltipMuted = isMoreOpen"
                @blur="isMoreTooltipMuted = isMoreOpen"
              >
                <template #icon>
                  <MeetMoreIcon />
                </template>
              </Button>
            </template>
          </Dropdown>
        </div>

        <ToolbarButton
          variant="active"
          :show-tooltip="isVisible"
          :title="__('End call')"
          @click="$emit('end-call')"
        >
          <MeetPhoneOffIcon class="text-ink-red-6 size-5" />
        </ToolbarButton>
      </div>
      <!-- //// Neoffice — i18n: text a person reads goes through __() (#1316) -->

      <div
        class="col-start-3 flex items-center justify-self-end gap-1.5 pointer-events-auto transition-all duration-500 px-2 py-1"
        role="group"
        :aria-label="__('Meeting side panels')"
        @mouseenter="onPointerEnter"
        @mouseleave="onPointerLeave"
        @focusin="onFocusIn"
        @focusout="onFocusOut"
      >
        <!-- //// Neoffice — our central SFU's call path, which upstream removed (de20a16cc0): manifest, « Meet on our own SFU ». -->
        <MeetingInfoPopover
          v-if="!isMobile"
          v-model:open="showMeetingInfo"
          :meeting-id="meetingId"
          :allow-encryption="!mediaOnly || mediaEncrypted"
          :show-tooltip="isVisible"
        />

        <ToolbarButton
          v-if="!isMobile"
          :active="isPeopleOpen"
          :show-tooltip="isVisible"
          variant="default"
          :title="__('Show participants')"
          @click="$emit('toggle-people')"
        >
          <MeetPeopleIcon />
          <span
            v-if="lobbyUserCount && lobbyUserCount > 0"
            class="absolute top-1 right-1 w-1.5 h-1.5 bg-red-500 rounded-full"
          />
        </ToolbarButton>

        <!-- //// Neoffice — our central SFU's call path, which upstream removed (de20a16cc0): manifest, « Meet on our own SFU ». -->
        <ToolbarButton
          v-if="!isMobile && (!mediaOnly || mediaChatEnabled)"
          :active="isChatOpen"
          :show-tooltip="isVisible"
          variant="default"
          :title="__('Show chat')"
          @click="$emit('toggle-chat')"
        >
          <MeetChatIcon />
          <span
            v-if="hasUnread && !isChatOpen"
            data-testid="toolbar-chat-unread"
            class="absolute top-2 right-2 w-1.5 h-1.5 bg-red-500 rounded-full"
          />
        </ToolbarButton>
      </div>
    </div>
  </div>

  <!-- //// Neoffice — our central SFU's call path, which upstream removed (de20a16cc0): manifest, « Meet on our own SFU ». -->
  <SettingsDialog
    v-model:open="showSettingsDialog"
    :meeting-id="meetingId"
    :is-preview="false"
    :enable-encryption-for-next-call="mediaOnly"
    @device-changed="$emit('device-changed', $event)"
  />
  <!-- //// Neoffice — i18n: text a person reads goes through __() (#1316) -->
  <Dialog
    v-if="isMobile"
    v-model:open="showMeetingInfo"
    :title="__('Meeting information')"
    size="sm"
  >
    <template #default>
      <!-- //// Neoffice — our central SFU's call path, which upstream removed (de20a16cc0): manifest, « Meet on our own SFU ». -->
      <MeetingInfoContent
        :meeting-id="meetingId"
        :show-heading="false"
        :allow-encryption="!mediaOnly || mediaEncrypted"
      />
    </template>
  </Dialog>
</template>

<script setup lang="ts">
import { Button, Dialog, Dropdown } from 'frappe-ui'
//// Neoffice — useTemplateRef added: the menu that takes the focus back when the translation is stopped
import {
  computed,
  onMounted,
  onScopeDispose,
  onUnmounted,
  ref,
  useTemplateRef,
  watch,
  type Component,
} from 'vue'

import { translate as __ } from '@/platform/translation'
import { useRootStore } from '@/stores/root'

//// Neoffice — our central SFU's call path, which upstream removed (de20a16cc0): manifest, « Meet on our own SFU ».
import { useE2EEState } from '../composables/useE2EEState'
import { useOwnsKeyboard } from '../composables/useKeyboardShortcuts'
import { useResponsiveGrid } from '../composables/useResponsiveGrid'
import { useToolbarReveal } from '../composables/useToolbarReveal'
import { autoHideToolbar } from '../data/mediaPreferences'
import MeetCameraIcon from '../icons/MeetCameraIcon.vue'
import MeetCameraOffIcon from '../icons/MeetCameraOffIcon.vue'
import MeetChatIcon from '../icons/MeetChatIcon.vue'
import MeetHandIcon from '../icons/MeetHandIcon.vue'
import MeetMicIcon from '../icons/MeetMicIcon.vue'
import MeetMicOffIcon from '../icons/MeetMicOffIcon.vue'
import MeetMoreIcon from '../icons/MeetMoreIcon.vue'
import MeetPeopleIcon from '../icons/MeetPeopleIcon.vue'
import MeetPhoneOffIcon from '../icons/MeetPhoneOffIcon.vue'
import MeetPresentIcon from '../icons/MeetPresentIcon.vue'
import MeetPresentPauseIcon from '../icons/MeetPresentPauseIcon.vue'
import MeetSmileIcon from '../icons/MeetSmileIcon.vue'
//// Neoffice — the captions of our own call server, read in the language each person chooses
import {
  CAPTION_LANGUAGES,
  type CaptionLanguage,
  type SpokenLanguage,
  type TranslatedVoice,
} from '../utils/captionLanguages'
import { canScreenShare, getPlatform } from '../utils/device'
import MeetingInfoContent from './MeetingInfoContent.vue'
import MeetingInfoPopover from './MeetingInfoPopover.vue'
import ReactionPicker from './ReactionPicker.vue'
import SettingsDialog from './settings/SettingsDialog.vue'
import ToolbarButton from './ToolbarButton.vue'

const $platform = getPlatform()

interface MoreOption {
  icon: string | Component
  label: string
  onClick: () => void
}

const props = defineProps<{
  isChatOpen: boolean
  //// Neoffice — our central SFU's call path, which upstream removed (de20a16cc0): manifest, « Meet on our own SFU ».
  mediaOnly?: boolean
  mediaEncrypted?: boolean
  mediaChatEnabled?: boolean
  mediaActivityEnabled?: boolean
  isPeopleOpen?: boolean
  hasUnread?: boolean
  lobbyUserCount?: number
  isMicOn: boolean
  isCameraOn: boolean
  isScreenSharing: boolean
  isHandRaised?: boolean
  isReactionPickerOpen?: boolean
  meetingId?: string
  meetingTitle?: string
  currentUser?: unknown
  isFullscreen?: boolean
  statsVisible?: boolean
  cameraPermissionGranted?: boolean
  microphonePermissionGranted?: boolean
  isCaptionsEnabled?: boolean
  areCaptionsAvailable: boolean
  canManageRecording?: boolean
  recordingStatus?: string
  recordingLoading?: boolean
  canShareDocument?: boolean
  focused?: boolean
  headerHeld?: boolean
  //// Neoffice — the notes of the call (a "séance"): the button, whether they run, whether a request is in flight
  canTakeNotes?: boolean
  notesActive?: boolean
  notesBusy?: boolean
  //// Neoffice — the captions of our call server: the language read (null: off; undefined: Flock's own switch), and
  //// whether this person lets their own voice be captioned (null until they answered)
  captionLanguage?: CaptionLanguage | null
  captionVoice?: boolean | null
  //// Neoffice — whether the call server says the translation, the language heard (null: none), and the voice that
  //// says one's own words
  canHearTranslation?: boolean
  hearingLanguage?: SpokenLanguage | null
  translatedVoice?: TranslatedVoice
}>()

const emit = defineEmits<{
  'toggle-chat': []
  'toggle-people': []
  'toggle-reactions': [emoji: string]
  'toggle-microphone': []
  'toggle-camera': []
  'toggle-screen-share': []
  'toggle-fullscreen': []
  'toggle-raise-hand': []
  //// Neoffice — on our call server, with the language to read (null: off)
  'toggle-captions': [language?: CaptionLanguage | null]
  'report-problem': []
  'toggle-stats': []
  'end-call': []
  'device-changed': [event: unknown]
  'update:isReactionPickerOpen': [value: boolean]
  'visibility-change': [visible: boolean]
  'manage-recording': []
  'share-document': []
  //// Neoffice — the host asks to take, or to end, the notes of the call
  'manage-notes': []
  //// Neoffice — whether one's own voice may be captioned
  'answer-caption-voice': [allowed: boolean, voice?: TranslatedVoice]
  //// Neoffice — the language to hear the meeting in (null: as it is spoken)
  'hear-translation': [language: SpokenLanguage | null]
}>()

//// Neoffice — where the translation is turned on: somebody at the keyboard who stops it goes on from there
const moreMenu = useTemplateRef<HTMLElement>('moreMenu')
defineExpose({ focusMoreOptions: () => moreMenu.value?.querySelector('button')?.focus() })

const { isMobile } = useResponsiveGrid()
//// Neoffice — our central SFU's call path, which upstream removed (de20a16cc0): manifest, « Meet on our own SFU ».
const { isContextReady: isE2EEContextReady } = useE2EEState()

//// Neoffice — on our call server the captions are read in a language: a submenu in place of upstream's switch
const captionLanguageOptions = () => {
  if (!props.areCaptionsAvailable) return []
  const choice = (language: CaptionLanguage | null, label: string) => ({
    label,
    selected: props.captionLanguage === language,
    onClick: () => {
      emit('toggle-captions', language)
      resetHideTimer()
    },
  })
  return [
    {
      icon: 'lucide-captions',
      label: __('Captions'),
      submenu: [
        choice(null, __('Off', null, 'Meet captions')),
        //// one language per person: who hears the translation reads the same one, or hides the text
        ...(props.hearingLanguage ? [] : [choice('original', __('As spoken'))]),
        {
          group: __('Translated into'),
          //// under its own name, never through the catalogue: « English », not « Anglais »
          options: CAPTION_LANGUAGES.filter(
            ({ code }) => !props.hearingLanguage || code === props.hearingLanguage,
          ).map(({ code, ownName }) => choice(code, ownName)),
        },
        ...(typeof props.captionVoice === 'boolean'
          ? [
              {
                group: __('My voice'),
                options: [
                  //// a whole line to click: a switch of this menu answers on its own button only, never on its words
                  {
                    label: props.captionVoice
                      ? __('Stop captioning what I say')
                      : __('Caption what I say'),
                    onClick: () => emit('answer-caption-voice', !props.captionVoice),
                  },
                  //// the voice chosen on the card can be changed afterwards
                  ...(props.captionVoice && props.canHearTranslation
                    ? [
                        ownVoice('woman', __('Translated by a woman’s voice')),
                        ownVoice('man', __('Translated by a man’s voice')),
                      ]
                    : []),
                ],
              },
            ]
          : []),
      ],
    },
  ]
}

const ownVoice = (voice: TranslatedVoice, label: string) => ({
  label,
  selected: props.translatedVoice === voice,
  onClick: () => emit('answer-caption-voice', true, voice),
})

//// Neoffice — the meeting heard in one's own language, said by the call server
const hearingOptions = () => {
  if (!props.canHearTranslation) return []
  const choice = (language: SpokenLanguage | null, label: string) => ({
    label,
    selected: (props.hearingLanguage ?? null) === language,
    onClick: () => {
      emit('hear-translation', language)
      resetHideTimer()
    },
  })
  return [
    {
      icon: 'lucide-headphones',
      label: __('Hear the translation'),
      submenu: [
        choice(null, __('Off', null, 'Meet translation')),
        {
          group: __('Hear in', null, 'Meet translation'),
          options: CAPTION_LANGUAGES.map(({ code, ownName }) => choice(code, ownName)),
        },
      ],
    },
  ]
}

const captionOptions = () =>
  props.areCaptionsAvailable
    ? [
        {
          icon: props.isCaptionsEnabled ? 'lucide-captions-off' : 'lucide-captions',
          label: props.isCaptionsEnabled ? __('Disable captions') : __('Enable captions'),
          onClick: () => {
            emit('toggle-captions')
            resetHideTimer()
          },
        },
      ]
    : []

const recordingOptions = () =>
  props.canManageRecording
    ? [
        {
          icon: ['Recording', 'Interrupted', 'Stopping'].includes(props.recordingStatus || '')
            ? 'lucide-circle-stop'
            : 'lucide-disc',
          label: ['Pending', 'Starting'].includes(props.recordingStatus || '')
            ? __('Starting capture…')
            : ['Recording', 'Interrupted', 'Stopping'].includes(props.recordingStatus || '')
              ? __('Stop capture')
              : __('Capture'),
          disabled:
            props.recordingLoading ||
            ['Pending', 'Starting', 'Stopping'].includes(props.recordingStatus || ''),
          onClick: () => {
            emit('manage-recording')
            resetHideTimer()
          },
        },
      ]
    : []

const diagnosticOptions = () => [
  {
    icon: 'lucide-activity',
    label: props.statsVisible ? __('Hide stats for nerds') : __('Stats for nerds'),
    onClick: () => {
      emit('toggle-stats')
      resetHideTimer()
    },
  },
  {
    icon: 'lucide-bug',
    label: __('Report an issue'),
    onClick: () => {
      emit('report-problem')
      resetHideTimer()
    },
  },
]

const presentOptions = computed(() => {
  if (!props.canShareDocument || (!canScreenShare() && !props.isScreenSharing)) return []
  return [
    {
      icon: props.isScreenSharing ? 'lucide-monitor-off' : 'lucide-monitor-up',
      label: props.isScreenSharing ? __('Stop sharing screen') : __('Share screen'),
      onClick: () => emit('toggle-screen-share'),
    },
    {
      icon: 'lucide-file-text',
      label: __('Share a file'),
      onClick: () => emit('share-document'),
    },
  ]
})

//// Neoffice — our central SFU's call path, which upstream removed (de20a16cc0): manifest, « Meet on our own SFU ».
const moreOptions = computed(() =>
  props.mediaOnly
    ? [
        //// Neoffice — our central SFU's call path, which upstream removed (de20a16cc0): manifest, « Meet on our own SFU ».
        ...(isMobile.value
          ? [
              {
                icon: 'lucide-info',
                label: __('Meeting information'),
                onClick: () => {
                  showMeetingInfo.value = true
                },
              },
              { icon: 'lucide-users', label: __('People'), onClick: () => emit('toggle-people') },
              ...(props.mediaChatEnabled
                ? [
                    {
                      icon: 'lucide-message-square',
                      label: __('Chat'),
                      onClick: () => emit('toggle-chat'),
                    },
                  ]
                : []),
            ]
          : []),
        ...recordingOptions(),
        //// Neoffice — undefined on the Flock page, which keeps upstream's switch
        ...(props.captionLanguage === undefined ? captionOptions() : captionLanguageOptions()),
        ...hearingOptions(),
        ...diagnosticOptions(),
        {
          icon: props.isFullscreen ? 'lucide-minimize' : 'lucide-maximize',
          label: props.isFullscreen ? __('Exit full screen') : __('Enter full screen'),
          onClick: () => emit('toggle-fullscreen'),
        },
        { icon: 'lucide-settings', label: __('Settings'), onClick: openSettings },
      ]
    : [
        ...recordingOptions(),
        //// Neoffice — undefined on the Flock page, which keeps upstream's switch
        ...(props.captionLanguage === undefined ? captionOptions() : captionLanguageOptions()),
        ...hearingOptions(),
        ...diagnosticOptions(),
        {
          //// Neoffice — our central SFU's call path, which upstream removed (de20a16cc0): manifest, « Meet on our own SFU ».
          icon: props.isFullscreen ? 'lucide-minimize' : 'lucide-maximize',
          label: props.isFullscreen ? __('Exit full screen') : __('Enter full screen'),
          onClick: () => {
            //// Neoffice — our central SFU's call path, which upstream removed (de20a16cc0): manifest, « Meet on our own SFU ».
            emit('toggle-fullscreen')
            resetHideTimer()
          },
        },
        //// Neoffice — our central SFU's call path, which upstream removed (de20a16cc0): manifest, « Meet on our own SFU ».
        ...(isMobile.value
          ? [
              {
                icon: 'lucide-info',
                label: __('Meeting information'),
                onClick: () => {
                  showMeetingInfo.value = true
                  resetHideTimer()
                },
              },
              {
                icon: 'lucide-users',
                label: __('People'),
                onClick: () => {
                  emit('toggle-people')
                },
              },
              {
                icon: 'lucide-message-square',
                label: __('Chat'),
                //// Neoffice — our central SFU's call path, which upstream removed (de20a16cc0): manifest, « Meet on our own SFU ».
                onClick: () => {
                  emit('toggle-chat')
                },
              },
            ]
          : []),
        //// Neoffice — our central SFU's call path, which upstream removed (de20a16cc0): manifest, « Meet on our own SFU ».
        {
          icon: 'lucide-settings',
          label: __('Settings'),
          onClick: openSettings,
        },
      ],
)

const isMoreOpen = ref(false)
const isMoreTooltipMuted = ref(false)
const isPresentOpen = ref(false)
watch(isMoreOpen, (open) => {
  if (open) isMoreTooltipMuted.value = true
})
const isPointerInside = ref(false)
const isFocusWithin = ref(false)
const showMeetingInfo = ref(false)
const showSettingsDialog = ref(false)
//// Neoffice — our central SFU's call path, which upstream removed (de20a16cc0): manifest, « Meet on our own SFU ».
const showMeetingInfoWhenE2EEReady = ref(false)
const ownsKeyboard = useOwnsKeyboard()
const reveal = useToolbarReveal({
  autoHide: () => autoHideToolbar.value,
  focused: () => !!props.focused,
  held: () =>
    isPointerInside.value ||
    isFocusWithin.value ||
    isMoreOpen.value ||
    isPresentOpen.value ||
    showMeetingInfo.value ||
    !!props.headerHeld ||
    !!props.isReactionPickerOpen,
})
const isVisible = reveal.isVisible
const showControls = reveal.show
const resetHideTimer = reveal.scheduleHide

function openSettings() {
  showSettingsDialog.value = true
  resetHideTimer()
}

const unregisterPaletteGroups = useRootStore().registerPaletteGroups('meet-meeting-toolbar', [
  {
    commands: [
      {
        id: 'meet-settings',
        label: __('Settings'),
        enterHint: __('open Meet settings'),
        icon: 'lucide-settings',
        keywords: ['audio', 'video', 'camera', 'microphone', 'devices'],
        run: openSettings,
      },
    ],
  },
])
onScopeDispose(unregisterPaletteGroups)

const handleActivity = (event) => {
  const touch = event.touches?.[0]
  reveal.onActivity(touch ?? (typeof event.clientY === 'number' ? event : undefined))
}

const onPointerEnter = () => {
  isPointerInside.value = true
  reveal.onEnter()
}

const onPointerLeave = () => {
  isPointerInside.value = false
  reveal.onLeave()
}

const onFocusIn = () => {
  isFocusWithin.value = true
  reveal.onEnter()
}

const onFocusOut = (event: FocusEvent) => {
  const next = event.relatedTarget
  if (
    next instanceof Node &&
    event.currentTarget instanceof Node &&
    event.currentTarget.contains(next)
  )
    return
  isFocusWithin.value = false
  reveal.onLeave()
}

const handleShortcut = (event) => {
  if ((event.ctrlKey || event.metaKey) && event.shiftKey && event.key.toLowerCase() === 'f') {
    event.preventDefault()
    emit('toggle-fullscreen')
    showControls()
    return
  }

  if (
    (event.ctrlKey || event.metaKey) &&
    ['d', 'e'].includes(event.key.toLowerCase()) &&
    ownsKeyboard()
  ) {
    showControls()
  }
}

//// Neoffice — our central SFU's call path, which upstream removed (de20a16cc0): manifest, « Meet on our own SFU ».
const handleHostE2EEEnabled = () => {
  if (!props.mediaOnly) showMeetingInfoWhenE2EEReady.value = true
}

const showMeetingInfoForReadyE2EE = () => {
  showMeetingInfoWhenE2EEReady.value = false
  showMeetingInfo.value = true
  showControls()
}
const handleReactionSelect = (emoji) => {
  emit('toggle-reactions', emoji)

  isPointerInside.value = false
  updateReactionPickerOpen(false)
  resetHideTimer()
}

const updateReactionPickerOpen = (value) => {
  emit('update:isReactionPickerOpen', value)
}

watch(isVisible, (val) => emit('visibility-change', val))

//// Neoffice — our central SFU's call path, which upstream removed (de20a16cc0): manifest, « Meet on our own SFU ».
watch([showMeetingInfoWhenE2EEReady, isE2EEContextReady], ([shouldShow, ready]) => {
  if (shouldShow && ready) {
    showMeetingInfoForReadyE2EE()
  }
})

onMounted(() => {
  resetHideTimer()

  document.addEventListener('mousemove', handleActivity, true)
  document.addEventListener('mousedown', handleActivity)
  document.addEventListener('touchstart', handleActivity)
  document.addEventListener('touchmove', handleActivity)
  document.addEventListener('keydown', handleShortcut)
  //// Neoffice — our central SFU's call path, which upstream removed (de20a16cc0): manifest, « Meet on our own SFU ».
  document.addEventListener('meet:e2ee-host-enabled', handleHostE2EEEnabled)
})

onUnmounted(() => {
  document.removeEventListener('mousemove', handleActivity, true)
  document.removeEventListener('mousedown', handleActivity)
  document.removeEventListener('touchstart', handleActivity)
  document.removeEventListener('touchmove', handleActivity)
  document.removeEventListener('keydown', handleShortcut)
  //// Neoffice — our central SFU's call path, which upstream removed (de20a16cc0): manifest, « Meet on our own SFU ».
  document.removeEventListener('meet:e2ee-host-enabled', handleHostE2EEEnabled)
})
</script>
