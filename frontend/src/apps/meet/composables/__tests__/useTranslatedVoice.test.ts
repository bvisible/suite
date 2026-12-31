//// Neoffice — added file (no upstream equivalent): a meeting heard in one's own language.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createApp, nextTick, ref } from 'vue'

import { setRealVoiceLevel } from '../../data/mediaPreferences'
import type { SpokenLanguage } from '../../utils/captionLanguages'
import { useTranslatedVoice } from '../useTranslatedVoice'

let unmount = () => {}

function mount({ isRefused = false } = {}) {
  const handlers = new Map<string, (data: unknown) => void>()
  const captions = {
    hearingLanguage: ref<SpokenLanguage | null>(null),
    translatedVoices: ref<ReadonlySet<string>>(new Set()),
    voices: ref<string[]>([]),
    hear: vi.fn(async (language: SpokenLanguage | null) => {
      if (!isRefused) captions.hearingLanguage.value = language
    }),
  }
  const player = {
    open: vi.fn(),
    setOutput: vi.fn(async () => {}),
    take: vi.fn(),
    drop: vi.fn(),
    clear: vi.fn(),
    close: vi.fn(),
  }
  const lowerVoices = vi.fn()
  let say!: (participantId: string | null) => void
  let translation!: ReturnType<typeof useTranslatedVoice>
  const app = createApp({
    setup() {
      translation = useTranslatedVoice({
        sfuClient: {
          on: (event, handler) => void handlers.set(event, handler),
          off: (event) => void handlers.delete(event),
        },
        captions,
        lowerVoices,
        createPlayer: (onSpeaker) => {
          say = onSpeaker
          return player
        },
      })
      return () => null
    },
  })
  app.mount(document.createElement('div'))
  unmount = () => app.unmount()
  const receive = (data: unknown) => handlers.get('stt:speech')?.(data)
  return {
    captions,
    player,
    lowerVoices,
    translation,
    receive,
    say: (id: string | null) => say(id),
  }
}

const PIECE = { participantId: 'ana', phrase: 1, audio: new ArrayBuffer(4), last: false }

beforeEach(() => {
  vi.useFakeTimers()
  setRealVoiceLevel(20)
})
afterEach(() => {
  unmount()
  vi.useRealTimers()
})

describe('useTranslatedVoice', () => {
  it('opens the sound within the click, before the server answered', () => {
    const { translation, player, captions } = mount()
    void translation.hear('fr')
    expect(player.open).toHaveBeenCalledBefore(captions.hear)
  })

  it('closes it again when the translation did not start', async () => {
    const { translation, player } = mount({ isRefused: true })
    await translation.hear('fr')
    expect(player.close).toHaveBeenCalled()
  })

  it('plays what the server says while the person hears, and nothing malformed', async () => {
    const { translation, player, receive } = mount()
    receive(PIECE)
    expect(player.take).not.toHaveBeenCalled()
    await translation.hear('fr')
    receive(PIECE)
    receive({ ...PIECE, audio: 'AAAA' })
    expect(player.take).toHaveBeenCalledOnce()
  })

  it('turns down the translated voices only, while one is said, and gives them back after it', async () => {
    const { translation, captions, lowerVoices, say } = mount()
    await translation.hear('fr')
    captions.translatedVoices.value = new Set(['ana', 'ben'])
    await nextTick()
    expect(lowerVoices).not.toHaveBeenCalled()

    say('ana')
    await nextTick()
    expect(lowerVoices).toHaveBeenLastCalledWith(['ana', 'ben'], 0.2)
    expect(translation.translatedVoiceOf.value).toBe('ana')

    say(null)
    await nextTick()
    expect(translation.translatedVoiceOf.value).toBeNull()
    expect(lowerVoices).toHaveBeenCalledOnce()
    vi.advanceTimersByTime(500)
    await nextTick()
    expect(lowerVoices).toHaveBeenLastCalledWith([], 0.2)
  })

  it('does not lift the voices between two phrases that follow each other', async () => {
    const { translation, lowerVoices, say } = mount()
    await translation.hear('fr')
    say('ana')
    say(null)
    vi.advanceTimersByTime(200)
    say('ana')
    vi.advanceTimersByTime(1_000)
    await nextTick()
    expect(lowerVoices.mock.calls).toEqual([[['ana'], 0.2]])
  })

  it('follows the level the person sets while listening', async () => {
    const { translation, lowerVoices, say } = mount()
    await translation.hear('fr')
    say('ana')
    await nextTick()
    setRealVoiceLevel(0)
    await nextTick()
    expect(lowerVoices).toHaveBeenLastCalledWith(['ana'], 0)
  })

  it('forgets what was to be said in the language of before', async () => {
    const { translation, player } = mount()
    await translation.hear('fr')
    await translation.hear('it')
    await nextTick()
    expect(player.clear).toHaveBeenCalledOnce()
    expect(player.close).not.toHaveBeenCalled()
  })

  it('says nothing more of who took their voice back', async () => {
    const { translation, captions, player } = mount()
    captions.voices.value = ['ana', 'ben']
    await translation.hear('fr')
    captions.voices.value = ['ben']
    await nextTick()
    expect(player.drop.mock.calls).toEqual([['ana']])
  })

  it('is silent, and the real voices are back at once, when the call or the listening ends', async () => {
    const { translation, captions, player, lowerVoices, say } = mount()
    await translation.hear('fr')
    say('ana')
    await nextTick()
    captions.hearingLanguage.value = null
    await nextTick()
    await nextTick()
    expect(player.close).toHaveBeenCalled()
    expect(lowerVoices).toHaveBeenLastCalledWith([], 0.2)
  })
})
