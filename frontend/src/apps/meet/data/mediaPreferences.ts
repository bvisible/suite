import { ref, type Ref } from 'vue'

import { readBoolean, readString, writeBoolean, writeString } from '@/utils/localStorage'

//// Neoffice — the voice that says a person's words in another language
import type { TranslatedVoice } from '../utils/captionLanguages'

export const micEnabled: Ref<boolean> = ref(readBoolean('mediaPref.mic', false))
export const cameraEnabled: Ref<boolean> = ref(readBoolean('mediaPref.camera', false))
export const selectedCameraId: Ref<string> = ref(readString('mediaPref.cameraId', ''))
export const selectedMicId: Ref<string> = ref(readString('mediaPref.micId', ''))
export const selectedSpeakerId: Ref<string> = ref(readString('mediaPref.speakerId', ''))
export const noiseCancellationEnabled: Ref<boolean> = ref(
  readBoolean('mediaPref.noiseCancellation', false),
)

export const pushToTalkEnabled: Ref<boolean> = ref(readBoolean('mediaPref.pushToTalk', false))

export const autoHideToolbar: Ref<boolean> = ref(readBoolean('mediaPref.autoHideToolbar', false))

export type VideoFit = 'fill' | 'fit'

const videoFitPreferenceKey = 'mediaPref.defaultVideoFit'
const savedVideoFit = readString(videoFitPreferenceKey)
export const defaultVideoFit = ref<VideoFit | undefined>(
  savedVideoFit === 'fill' || savedVideoFit === 'fit' ? savedVideoFit : undefined,
)

export function setDefaultVideoFit(value: VideoFit): void {
  defaultVideoFit.value = value
  writeString(videoFitPreferenceKey, value)
}

export function setNoiseCancellationEnabled(val: boolean): void {
  noiseCancellationEnabled.value = !!val
  writeBoolean('mediaPref.noiseCancellation', noiseCancellationEnabled.value)
}

export function setPushToTalkEnabled(val: boolean): void {
  pushToTalkEnabled.value = !!val
  writeBoolean('mediaPref.pushToTalk', pushToTalkEnabled.value)
}

export function setAutoHideToolbar(val: boolean): void {
  autoHideToolbar.value = !!val
  writeBoolean('mediaPref.autoHideToolbar', autoHideToolbar.value)
}

export function setMicEnabled(val: boolean): void {
  micEnabled.value = !!val
  writeBoolean('mediaPref.mic', micEnabled.value)
}

export function setCameraEnabled(val: boolean): void {
  cameraEnabled.value = !!val
  writeBoolean('mediaPref.camera', cameraEnabled.value)
}

export function setSelectedCameraId(deviceId: string): void {
  selectedCameraId.value = deviceId || ''
  writeString('mediaPref.cameraId', selectedCameraId.value)
}

export function setSelectedMicId(deviceId: string): void {
  selectedMicId.value = deviceId || ''
  writeString('mediaPref.micId', selectedMicId.value)
}

export function setSelectedSpeakerId(deviceId: string): void {
  selectedSpeakerId.value = deviceId || ''
  writeString('mediaPref.speakerId', selectedSpeakerId.value)
}

//// Neoffice — a meeting heard in one's own language: how loud the real voices stay while their translation is said
//// (percent), and the voice that says one's own words to the others, a woman's until the person chose.
const DEFAULT_REAL_VOICE_LEVEL = 20

function readRealVoiceLevel(): number {
  const level = Number.parseInt(readString('mediaPref.realVoiceLevel', ''), 10)
  return level >= 0 && level <= 100 ? level : DEFAULT_REAL_VOICE_LEVEL
}

function readTranslatedVoice(): TranslatedVoice {
  return readString('mediaPref.translatedVoice', '') === 'man' ? 'man' : 'woman'
}

export const realVoiceLevel: Ref<number> = ref(readRealVoiceLevel())
export const translatedVoice: Ref<TranslatedVoice> = ref(readTranslatedVoice())

export function setRealVoiceLevel(level: number): void {
  realVoiceLevel.value = Math.min(100, Math.max(0, Math.round(level)))
  writeString('mediaPref.realVoiceLevel', String(realVoiceLevel.value))
}

export function setTranslatedVoice(voice: TranslatedVoice): void {
  translatedVoice.value = voice
  writeString('mediaPref.translatedVoice', voice)
}

export const automaticPictureInPicture = ref(
  readBoolean('mediaPref.automaticPictureInPicture', true),
)

export function setAutomaticPictureInPicture(value: boolean): void {
  automaticPictureInPicture.value = value
  writeBoolean('mediaPref.automaticPictureInPicture', value)
}

export function loadMediaPreferences(): void {
  automaticPictureInPicture.value = readBoolean('mediaPref.automaticPictureInPicture', true)
  micEnabled.value = readBoolean('mediaPref.mic', true)
  cameraEnabled.value = readBoolean('mediaPref.camera', true)
  selectedCameraId.value = readString('mediaPref.cameraId', '')
  selectedSpeakerId.value = readString('mediaPref.speakerId', '')
  selectedMicId.value = readString('mediaPref.micId', '')
  noiseCancellationEnabled.value = readBoolean('mediaPref.noiseCancellation', false)
  pushToTalkEnabled.value = readBoolean('mediaPref.pushToTalk', false)
  autoHideToolbar.value = readBoolean('mediaPref.autoHideToolbar', false)
  //// Neoffice — see above
  realVoiceLevel.value = readRealVoiceLevel()
  translatedVoice.value = readTranslatedVoice()
}
