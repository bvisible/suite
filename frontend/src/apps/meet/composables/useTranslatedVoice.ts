//// Neoffice — added file (no upstream equivalent): to hear a meeting in one's own language. Plays what the call
//// server says, and turns down, while it does, the real voices of the people it translates. The voice of somebody who
//// speaks the language of the listener is left as it is.
import { computed, onMounted, onScopeDispose, onUnmounted, ref, watch, type Ref } from 'vue'

import { realVoiceLevel, selectedSpeakerId } from '../data/mediaPreferences'
import { isUnknownRecord } from '../types'
import type { SpokenLanguage } from '../utils/captionLanguages'
import type { SFUClient } from '../utils/SFUClient'
import { TranslatedVoicePlayer, type SpeechPiece } from '../utils/translatedVoicePlayer'

/** The real voices stay down between two phrases that follow each other, instead of jumping up and down. */
const HOLD_MS = 400

interface TranslatedVoiceDeps {
  sfuClient: Pick<SFUClient, 'on' | 'off'>
  captions: {
    hearingLanguage: Ref<SpokenLanguage | null>
    /** The people whose last words were in another language than the one heard. */
    translatedVoices: Ref<ReadonlySet<string>>
    /** The people who let their voice be captioned. */
    voices: Ref<string[]>
    hear: (language: SpokenLanguage | null) => Promise<void>
  }
  /** Turns these voices down to this level (0 to 1), and gives the others back. */
  lowerVoices: (participantIds: string[], level: number) => void
  createPlayer?: (
    onSpeaker: (participantId: string | null) => void,
  ) => Pick<TranslatedVoicePlayer, 'open' | 'setOutput' | 'take' | 'drop' | 'clear' | 'close'>
}

export function useTranslatedVoice(deps: TranslatedVoiceDeps) {
  const { captions, sfuClient } = deps
  /** Whose words are being said, translated, right now. */
  const translatedVoiceOf = ref<string | null>(null)
  /** Who has to stay down: the same, and still that person for a moment after their last word. */
  const loweredFor = ref<string | null>(null)
  let holdTimer: ReturnType<typeof setTimeout> | undefined

  const onSpeaker = (participantId: string | null) => {
    translatedVoiceOf.value = participantId
    clearTimeout(holdTimer)
    if (participantId) loweredFor.value = participantId
    else holdTimer = setTimeout(() => (loweredFor.value = null), HOLD_MS)
  }
  const player = deps.createPlayer?.(onSpeaker) ?? new TranslatedVoicePlayer({ onSpeaker })

  const lowered = computed(() =>
    loweredFor.value ? [...new Set([...captions.translatedVoices.value, loweredFor.value])] : [],
  )
  watch([lowered, realVoiceLevel], ([people, level]) => deps.lowerVoices(people, level / 100))

  const hear = async (language: SpokenLanguage | null) => {
    if (language) player.open(selectedSpeakerId.value)
    await captions.hear(language)
    if (!captions.hearingLanguage.value) stop()
  }

  const stop = () => {
    player.close()
    clearTimeout(holdTimer)
    translatedVoiceOf.value = null
    loweredFor.value = null
  }

  watch(captions.hearingLanguage, (language, before) => {
    if (!language) stop()
    // what was still to be said is in the language of before
    else if (before) player.clear()
  })
  watch(selectedSpeakerId, (speakerId) => void player.setOutput(speakerId))
  watch(captions.voices, (now, before) => {
    for (const participantId of before) if (!now.includes(participantId)) player.drop(participantId)
  })

  const handleSpeech = (data: unknown) => {
    if (captions.hearingLanguage.value && isSpeechPiece(data)) player.take(data)
  }
  onMounted(() => sfuClient.on('stt:speech', handleSpeech))
  onUnmounted(() => sfuClient.off('stt:speech', handleSpeech))
  onScopeDispose(stop)

  return { translatedVoiceOf, hear }
}

function isSpeechPiece(data: unknown): data is SpeechPiece {
  return (
    isUnknownRecord(data) &&
    typeof data.participantId === 'string' &&
    typeof data.phrase === 'number' &&
    typeof data.last === 'boolean' &&
    (data.audio instanceof ArrayBuffer || ArrayBuffer.isView(data.audio))
  )
}
