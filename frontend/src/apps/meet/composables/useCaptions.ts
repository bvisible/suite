//// Neoffice — added file (no upstream equivalent): upstream deleted it with its own SFU (de20a16cc0); our calls run on our central SFU. Goes when they move to Flock.
//
// The captions of a call, each person reading them in the language they choose. Separate choices:
//   * to READ captions, in a language (`selectLanguage`): it concerns this person only;
//   * to HEAR the translation too (`hear`), said by the call server: one language per person, the text is in the same
//     one, and can be hidden meanwhile. The sound itself is played by useTranslatedVoice.ts;
//   * to let one's own VOICE be read (`answerVoice`): asked of everybody once somebody reads, never assumed.
// The call server listens to nobody who did not say yes, keeps nothing, and says itself whether it can do captions:
// until it did, the menu is not offered.
import { toast } from 'frappe-ui'
import { computed, onMounted, onUnmounted, ref, watch } from 'vue'

import { translate as __ } from '@/platform/translation'

import { setTranslatedVoice, translatedVoice } from '../data/mediaPreferences'
import { isUnknownRecord } from '../types'
import type { CaptionLanguage, SpokenLanguage, TranslatedVoice } from '../utils/captionLanguages'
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

/**
 * `trouble`: the engines do not answer. `waiting`: nobody has let their voice be captioned yet. The same two for
 * somebody who hears the translation, and `voice-trouble`: it is written, but no voice says it.
 */
export type CaptionNotice =
  'trouble' | 'waiting' | 'hearing-trouble' | 'hearing-waiting' | 'voice-trouble'

/** What one person asks of the call server: a language to read, a language to hear, the same when both are asked. */
interface Choice {
  reading: CaptionLanguage | null
  hearing: SpokenLanguage | null
}

type VoiceAnswer = 'allowed' | 'refused' | 'unanswered'

interface CaptionsDeps {
  sfuClient: Pick<SFUClient, 'sendRequest' | 'on' | 'off' | 'isConnected' | 'isE2EERequired'>
  meetingId?: string
  /** The identifier the call server knows this person by. */
  currentUserId?: () => string | null
  /** The name the others see for this person. */
  currentUserName?: () => string | null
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
  /** The language this person hears the translation in, null when they hear only the real voices. */
  const hearingLanguage = ref<SpokenLanguage | null>(null)
  const captionLines = ref<CaptionLine[]>([])
  const isAvailable = ref(false)
  /** Somebody in the call reads captions, and who turned them on: null when it is this person. */
  const isActive = ref(false)
  const startedBy = ref<string | null>(null)
  /** That person asked to hear the translation, not only to read. */
  const isStartedToHear = ref(false)
  const isWorking = ref(true)
  /** The people who let their voice be captioned; null while the server did not say. */
  const agreed = ref<string[] | null>(null)
  const voices = computed(() => agreed.value ?? [])
  /** `none`: this server has no voice. `silent`: it has one, which does not answer. */
  const speech = ref<'none' | 'on' | 'silent'>('none')
  const canHear = computed(() => isAvailable.value && speech.value !== 'none')
  /** The people whose last words were translated: heard, they are turned down while their translation is said. */
  const translatedVoices = ref<ReadonlySet<string>>(new Set())
  const voice = ref<VoiceAnswer>(rememberedAnswer())
  const isAsked = computed(
    () => isAvailable.value && isActive.value && voice.value === 'unanswered',
  )

  /** Why the screen of a reader stays empty: said, or the button seems to do nothing. */
  const notice = computed<CaptionNotice | null>(() => {
    const isHearing = hearingLanguage.value !== null
    if (!isCaptionsEnabled.value && !isHearing) return null
    if (!isWorking.value) return isHearing ? 'hearing-trouble' : 'trouble'
    if (agreed.value?.length === 0) return isHearing ? 'hearing-waiting' : 'waiting'
    return isHearing && speech.value === 'silent' ? 'voice-trouble' : null
  })

  let nextCaptionId = 0
  let desired: Choice = { reading: null, hearing: null }
  /** What was read before the translation was heard: it comes back when it stops. */
  let readBefore: CaptionLanguage | null = null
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
    if (!isCaptionsEnabled.value && !hearingLanguage.value) return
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
    if (segment.isFinal && segment.text) {
      const people = new Set(translatedVoices.value)
      if (segment.translated === true) people.add(segment.participantId)
      else people.delete(segment.participantId)
      translatedVoices.value = people
    }
    if (!isCaptionsEnabled.value) return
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
    startedBy.value =
      typeof data.startedBy === 'string' && data.startedBy !== deps.currentUserName?.()
        ? data.startedBy
        : null
    isStartedToHear.value = data.startedToHear === true
    isWorking.value = data.working !== false
    agreed.value = Array.isArray(data.voices)
      ? data.voices.filter((id): id is string => typeof id === 'string')
      : null
    //// a call server from before the translated voices does not speak of them
    speech.value = data.speech === 'on' || data.speech === 'silent' ? data.speech : 'none'
    if (!data.active || voice.value !== 'allowed') return
    if (data.session !== answeredFor) {
      voice.value = 'unanswered'
      return
    }
    const me = deps.currentUserId?.()
    if (me && agreed.value && !agreed.value.includes(me)) void repeatAnswer()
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

  // ---- reading, and hearing ----

  const current = (): Choice => ({
    reading: captionLanguage.value,
    hearing: hearingLanguage.value,
  })

  const applyChoice = async () => {
    if (isApplying) return
    isApplying = true
    while (!isSameChoice(desired, current())) {
      const wanted = desired
      const before = current()
      const request = requestOf(wanted)
      if (isSameRequest(request, requestOf(before))) {
        // the text hidden or shown again while the translation is heard: nothing the server has to know
        show(wanted)
        continue
      }
      try {
        const view: unknown = await sfuClient.sendRequest('stt:toggle', request)
        if (request.enabled && !isAvailable.value) desired = { reading: null, hearing: null }
        else if (wanted.hearing && !(isUnknownRecord(view) && view.hears === true)) {
          // the server lost its voice meanwhile: the person reads in that language, and is told
          const readable: Choice = { reading: wanted.hearing, hearing: null }
          if (wanted === desired) desired = readable
          show(readable)
          toast.error(__('Could not turn on the translation'))
        } else show(wanted)
      } catch (error) {
        console.error('Failed to change captions:', error)
        if (error instanceof SFURequestError && error.code === 'DISCONNECTED') {
          // the choice is sent again when the connection is back (restoreCaptionSubscription)
          show(wanted)
        } else if (wanted === desired) {
          // without an answer the captions are not on: saying they are left the person waiting for nothing
          desired = before
          toast.error(failureOf(before, wanted))
        }
      }
    }
    isApplying = false
  }

  /** What is on the screen in another language does not mix with the new one. */
  const show = ({ reading, hearing }: Choice) => {
    if (reading !== captionLanguage.value) captionLines.value = []
    if (hearing !== hearingLanguage.value) translatedVoices.value = new Set()
    captionLanguage.value = reading
    hearingLanguage.value = hearing
  }

  const showNothing = () => {
    desired = { reading: null, hearing: null }
    readBefore = null
    show(desired)
  }

  const selectLanguage = (language: CaptionLanguage | null = null) => {
    restoreGeneration++
    if (!sfuClient.isConnected() || !isAvailable.value) return Promise.resolve()
    const { hearing } = desired
    // one language per person: heard and read are the same
    const reading = hearing && language ? hearing : language
    if (hearing) readBefore = reading
    desired = { reading, hearing }
    return applyChoice()
  }

  /** To hear the translation in this language, and read it too; null gives the real voices back alone. */
  const hear = (language: SpokenLanguage | null) => {
    restoreGeneration++
    if (!sfuClient.isConnected() || !isAvailable.value) return Promise.resolve()
    const { reading, hearing } = desired
    if (language) {
      if (!canHear.value) return Promise.resolve()
      if (!hearing) readBefore = reading
      const isTextHidden = hearing !== null && reading === null
      desired = { reading: isTextHidden ? null : language, hearing: language }
    } else if (hearing) {
      desired = { reading: readBefore, hearing: null }
      readBefore = null
    }
    return applyChoice()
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

  /** The voice that says this person's words: told to a server that has one, which forgets it with the connection. */
  const spokenBy = () => (canHear.value ? { spokenBy: translatedVoice.value } : {})

  const answerVoice = async (allowed: boolean, chosen?: TranslatedVoice) => {
    const before = voice.value
    if (chosen) setTranslatedVoice(chosen)
    // a no holds at once, whatever the server answers; a yes only once the server has it
    if (!allowed) voice.value = 'refused'
    answeredAt = now()
    try {
      const answer = allowed ? { allowed, ...spokenBy() } : { allowed }
      const view: unknown = await sfuClient.sendRequest('stt:voice', answer)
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
      await sfuClient.sendRequest('stt:voice', {
        allowed: true,
        session: answeredFor,
        ...spokenBy(),
      })
    } catch (error) {
      //// our call server names the refusal in `error`, which becomes the message: it sends no code
      if (error instanceof SFUResponseError && error.message === 'session_over') {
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
      showNothing()
      return false
    }
    if (voice.value === 'allowed') {
      answeredAt = 0
      await repeatAnswer()
    }
    const request = requestOf(current())
    if (!request.enabled) return false
    try {
      await sfuClient.sendRequest('stt:toggle', request)
      return true
    } catch (error) {
      console.error('Failed to restore captions after reconnect:', error)
      const willRetry = error instanceof SFURequestError && error.code === 'DISCONNECTED'
      if (generation === restoreGeneration && !willRetry) showNothing()
      return willRetry
    }
  }

  const disableCaptionsForE2EE = () => {
    const wasOn = captionLanguage.value !== null || hearingLanguage.value !== null
    isEncrypted = true
    isAvailable.value = false
    isActive.value = false
    showNothing()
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
    showNothing()
    captionLines.value = []
    isActive.value = false
    startedBy.value = null
    isStartedToHear.value = false
    isWorking.value = true
    agreed.value = null
    //// who leaves the call and comes back is asked again
    if (voice.value === 'allowed') voice.value = 'unanswered'
    answeredFor = null
    nextCaptionId = 0
  }

  return {
    captionLanguage,
    isCaptionsEnabled,
    hearingLanguage,
    captionLines,
    isAvailable,
    canHear,
    isActive,
    notice,
    startedBy,
    isStartedToHear,
    voices,
    translatedVoices,
    voice,
    isAsked,
    refresh,
    selectLanguage,
    hear,
    answerVoice,
    restoreCaptionSubscription,
    disableCaptionsForE2EE,
    reset,
  }
}

type CaptionRequest = { enabled: boolean; language?: CaptionLanguage; hears?: true }

function requestOf({ reading, hearing }: Choice): CaptionRequest {
  if (hearing) return { enabled: true, language: hearing, hears: true }
  return reading ? { enabled: true, language: reading } : { enabled: false }
}

function isSameChoice(one: Choice, other: Choice): boolean {
  return one.reading === other.reading && one.hearing === other.hearing
}

function isSameRequest(one: CaptionRequest, other: CaptionRequest): boolean {
  return one.language === other.language && one.hears === other.hears
}

function failureOf(before: Choice, wanted: Choice): string {
  if (wanted.hearing) return __('Could not turn on the translation')
  if (before.hearing) return __('Could not turn off the translation')
  return wanted.reading ? __('Could not turn on captions') : __('Could not turn off captions')
}
