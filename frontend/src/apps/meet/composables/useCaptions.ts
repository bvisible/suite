//// Neoffice — added file (no upstream equivalent): upstream deleted it with its own SFU (de20a16cc0); our calls run on our central SFU. Goes when they move to Flock.
//
// The captions of a call, each person reading them in the language they choose. Two separate choices:
//   * to READ captions, in a language (`selectLanguage`): it concerns this person only;
//   * to let one's own VOICE be read (`answerVoice`): asked of everybody once somebody reads, never assumed.
// The call server listens to nobody who did not say yes, keeps nothing, and says itself whether it can do captions:
// until it did, the menu is not offered.
import { toast } from 'frappe-ui'
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'

import { translate as __ } from '@/platform/translation'

import { isUnknownRecord } from '../types'
import type { CaptionLanguage } from '../utils/captionLanguages'
import { SFURequestError, SFUResponseError, type SFUClient } from '../utils/SFUClient'
import { useE2EEState } from './useE2EEState'

interface CaptionLine {
  id: string
  participantId: string
  participantName: string
  text: string
  isFinal?: boolean
}

interface CaptionSegment {
  participantId: string
  participantName?: string
  text: string
  isFinal?: boolean
}

/** `trouble`: the engines do not answer. `waiting`: nobody has let their voice be captioned yet. */
export type CaptionNotice = 'trouble' | 'waiting'

type VoiceAnswer = 'allowed' | 'refused' | 'unanswered'

interface CaptionsDeps {
  sfuClient: Pick<SFUClient, 'sendRequest' | 'on' | 'off' | 'isConnected' | 'isE2EERequired'>
  meetingId?: string
  /** The identifier the call server knows this person by. */
  currentUserId?: () => string | null
  /** Where a no for one's own voice is kept, so that a reload of the page does not ask again. A yes is not. */
  storage?: Pick<Storage, 'getItem' | 'setItem' | 'removeItem'> | null
  now?: () => number
}

/**
 * The server forgets a yes with the connection that gave it. The same page gives it again, at most this often, and for
 * the captions it was given for only: when they stop and come back, everybody is asked again.
 */
const REPEAT_ANSWER_MS = 5_000

export function useCaptions(deps: CaptionsDeps) {
  const { sfuClient } = deps
  const now = deps.now ?? Date.now
  const storage =
    deps.storage === undefined && typeof sessionStorage !== 'undefined'
      ? sessionStorage
      : (deps.storage ?? null)
  const { isContextReady: isE2EEContextReady } = useE2EEState()

  /** The language this person reads, null when they read no captions. */
  const captionLanguage = ref<CaptionLanguage | null>(null)
  const isCaptionsEnabled = computed(() => captionLanguage.value !== null)
  const captionLines = ref<CaptionLine[]>([])
  const isAvailable = ref(false)
  /** Somebody in the call reads captions, and who turned them on. */
  const isActive = ref(false)
  const startedBy = ref<string | null>(null)
  const isWorking = ref(true)
  const hasVoices = ref(true)
  const voice = ref<VoiceAnswer>(rememberedAnswer())
  const isAsked = computed(
    () => isAvailable.value && isActive.value && voice.value === 'unanswered',
  )

  /** Why the screen of a reader stays empty: said, or the button seems to do nothing. */
  const notice = computed<CaptionNotice | null>(() => {
    if (!isCaptionsEnabled.value) return null
    if (!isWorking.value) return 'trouble'
    return hasVoices.value ? null : 'waiting'
  })

  let nextCaptionId = 0
  let desired: CaptionLanguage | null = null
  let isApplying = false
  let isEncrypted = sfuClient.isE2EERequired()
  let hasRequestedE2EECleanup = false
  let restoreGeneration = 0
  let answeredAt = 0
  /** The captions the yes was given for: the server changes this each time they start. */
  let answeredFor: string | null = null

  // ---- what is written on the screen ----

  const addCaptionLine = (segment: CaptionSegment) => {
    const text = segment.text?.trim() || ''
    const draftIndex = captionLines.value.findIndex(
      (line) => line.participantId === segment.participantId && !line.isFinal,
    )

    if (segment.isFinal && !text) {
      if (draftIndex >= 0) captionLines.value.splice(draftIndex, 1)
      return
    }
    if (!text) return

    const line: CaptionLine = {
      id: draftIndex >= 0 ? captionLines.value[draftIndex].id : `caption-${nextCaptionId++}`,
      participantId: segment.participantId,
      participantName: segment.participantName || segment.participantId,
      text,
      isFinal: segment.isFinal,
    }

    if (draftIndex >= 0) {
      captionLines.value.splice(draftIndex, 1, line)
    } else {
      captionLines.value.push(line)
    }

    if (captionLines.value.length > 50) {
      captionLines.value = captionLines.value.slice(-50)
    }
  }

  const handleSttSegment = (data: unknown) => {
    if (!isCaptionsEnabled.value) return
    if (!isUnknownRecord(data) || !isUnknownRecord(data.segment)) return
    const segment = data.segment
    if (
      typeof segment.participantId !== 'string' ||
      typeof segment.text !== 'string' ||
      typeof segment.timestamp !== 'string' ||
      (segment.participantName !== undefined && typeof segment.participantName !== 'string') ||
      (segment.isFinal !== undefined && typeof segment.isFinal !== 'boolean')
    )
      return
    addCaptionLine({
      participantId: segment.participantId,
      participantName: segment.participantName || segment.participantId,
      text: segment.text,
      isFinal: segment.isFinal,
    })
  }

  // ---- where the call server says things stand ----

  const handleState = (data: unknown) => {
    if (!isUnknownRecord(data) || typeof data.active !== 'boolean' || isEncrypted) return
    isActive.value = data.active
    startedBy.value = typeof data.startedBy === 'string' ? data.startedBy : null
    isWorking.value = data.working !== false
    hasVoices.value = !Array.isArray(data.voices) || data.voices.length > 0
    if (!data.active || voice.value !== 'allowed') return
    if (data.session !== answeredFor) {
      voice.value = 'unanswered'
      return
    }
    const me = deps.currentUserId?.()
    if (me && Array.isArray(data.voices) && !data.voices.includes(me)) void repeatAnswer()
  }

  /** Asked once the call is set up: can this server do captions, and does somebody read them already? */
  const refresh = async () => {
    if (isEncrypted || !sfuClient.isConnected()) return
    try {
      const view: unknown = await sfuClient.sendRequest('stt:get_state', {})
      if (isEncrypted || !isUnknownRecord(view) || view.available !== true) return
      isAvailable.value = true
      handleState(view)
    } catch {
      // an older call server does not answer, one without the engines refuses: nothing to offer
      isAvailable.value = false
    }
  }

  // ---- reading ----

  const applyLanguage = async () => {
    if (isApplying) return
    isApplying = true
    while (desired !== captionLanguage.value) {
      const requested = desired
      try {
        await sfuClient.sendRequest(
          'stt:toggle',
          requested ? { enabled: true, language: requested } : { enabled: false },
        )
        if (!requested || isAvailable.value) show(requested)
        else desired = null
      } catch (error) {
        console.error('Failed to change captions:', error)
        if (error instanceof SFURequestError && error.code === 'DISCONNECTED') {
          // the choice is sent again when the connection is back (restoreCaptionSubscription)
          show(requested)
        } else if (requested === desired) {
          // without an answer the captions are not on: saying they are left the person waiting for nothing
          desired = captionLanguage.value
          toast.error(
            requested ? __('Could not turn on captions') : __('Could not turn off captions'),
          )
        }
      }
    }
    isApplying = false
  }

  /** What is on the screen in another language does not mix with the new one. */
  const show = (language: CaptionLanguage | null) => {
    if (language !== captionLanguage.value) captionLines.value = []
    captionLanguage.value = language
  }

  const selectLanguage = (language: CaptionLanguage | null = null) => {
    restoreGeneration++
    if (!sfuClient.isConnected() || !isAvailable.value) return Promise.resolve()
    desired = language
    return applyLanguage()
  }

  // ---- one's own voice ----

  function answerKey() {
    return `meet-captions-voice:${deps.meetingId ?? ''}`
  }

  function rememberedAnswer(): VoiceAnswer {
    try {
      return storage?.getItem(answerKey()) === 'refused' ? 'refused' : 'unanswered'
    } catch {
      return 'unanswered'
    }
  }

  const answerVoice = async (allowed: boolean) => {
    const before = voice.value
    // a no holds at once, whatever the server answers; a yes only once the server has it
    if (!allowed) voice.value = 'refused'
    answeredAt = now()
    try {
      const view: unknown = await sfuClient.sendRequest('stt:voice', { allowed })
      answeredFor = isUnknownRecord(view) && typeof view.session === 'string' ? view.session : null
      voice.value = allowed ? 'allowed' : 'refused'
      try {
        if (allowed) storage?.removeItem(answerKey())
        else storage?.setItem(answerKey(), 'refused')
      } catch {
        // private browsing: the page asks again after a reload
      }
    } catch (error) {
      console.error('Failed to answer for the captions:', error)
      voice.value = before
      toast.error(__('Your answer did not reach the call. Please try again.'))
    }
  }

  const repeatAnswer = async () => {
    if (!answeredFor || now() - answeredAt < REPEAT_ANSWER_MS) return
    answeredAt = now()
    try {
      await sfuClient.sendRequest('stt:voice', { allowed: true, session: answeredFor })
    } catch (error) {
      if (error instanceof SFUResponseError && error.code === 'session_over') {
        voice.value = 'unanswered'
        return
      }
      console.error('Failed to repeat the answer for the captions:', error)
    }
  }

  // ---- a new connection, an encrypted call ----

  const restoreCaptionSubscription = async (): Promise<boolean> => {
    const generation = ++restoreGeneration
    if (!sfuClient.isConnected() || sfuClient.isE2EERequired()) {
      desired = null
      show(null)
      return false
    }
    if (voice.value === 'allowed') {
      answeredAt = 0
      await repeatAnswer()
    }
    const language = captionLanguage.value
    if (!language) return false
    try {
      await sfuClient.sendRequest('stt:toggle', { enabled: true, language })
      return true
    } catch (error) {
      console.error('Failed to restore captions after reconnect:', error)
      const willRetry = error instanceof SFURequestError && error.code === 'DISCONNECTED'
      if (generation === restoreGeneration && !willRetry) {
        desired = null
        show(null)
      }
      return willRetry
    }
  }

  const disableCaptionsForE2EE = () => {
    const wasOn = captionLanguage.value !== null
    isEncrypted = true
    isAvailable.value = false
    isActive.value = false
    desired = null
    show(null)
    if (wasOn && sfuClient.isConnected() && !hasRequestedE2EECleanup) {
      hasRequestedE2EECleanup = true
      void sfuClient
        .sendRequest('stt:toggle', { enabled: false })
        .catch((error) => console.error('Failed to clean up captions for E2EE:', error))
    }
  }

  onMounted(() => {
    sfuClient.on('stt:segment', handleSttSegment)
    sfuClient.on('stt:state', handleState)
    document.addEventListener('meet:e2ee-host-enabled', disableCaptionsForE2EE)
  })

  onUnmounted(() => {
    sfuClient.off('stt:segment')
    sfuClient.off('stt:state')
    document.removeEventListener('meet:e2ee-host-enabled', disableCaptionsForE2EE)
  })

  watch(isE2EEContextReady, (ready) => {
    if (ready) disableCaptionsForE2EE()
  })

  const reset = () => {
    desired = null
    captionLanguage.value = null
    captionLines.value = []
    isActive.value = false
    startedBy.value = null
    isWorking.value = true
    hasVoices.value = true
    //// who leaves the call and comes back is asked again
    if (voice.value === 'allowed') voice.value = 'unanswered'
    answeredFor = null
    nextCaptionId = 0
  }

  return {
    captionLanguage,
    isCaptionsEnabled,
    captionLines,
    isAvailable,
    isActive,
    notice,
    startedBy,
    voice,
    isAsked,
    refresh,
    selectLanguage,
    answerVoice,
    restoreCaptionSubscription,
    disableCaptionsForE2EE,
    reset,
  }
}
