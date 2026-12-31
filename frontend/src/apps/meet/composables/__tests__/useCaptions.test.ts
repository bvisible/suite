//// Neoffice — added file (no upstream equivalent): upstream deleted it with its own SFU (de20a16cc0); our calls run on our central SFU. Goes when they move to Flock.
import { fromPartial } from '@total-typescript/shoehorn'
import { toast } from 'frappe-ui'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createApp } from 'vue'

import { setTranslatedVoice } from '../../data/mediaPreferences'
import { SFURequestError, SFUResponseError } from '../../utils/SFUClient'
import { useCaptions } from '../useCaptions'

vi.mock('frappe-ui', () => ({
  toast: { error: vi.fn() },
}))

const AVAILABLE = {
  available: true,
  active: false,
  startedBy: null,
  voices: [],
  working: true,
  session: 'first',
}

/** A call server that also says the translations. */
const WITH_VOICE = { ...AVAILABLE, speech: 'on', hears: true }

/** What the call server answers to a request: a view, nothing, later, or an error thrown. */
type Reply = (event: string) => (typeof AVAILABLE & { hears?: boolean }) | Promise<void> | void

function createSfuClient({
  connected = true,
  e2ee = false,
  reply,
}: { connected?: boolean; e2ee?: boolean; reply?: Reply } = {}) {
  return {
    isConnected: vi.fn(() => connected),
    isE2EERequired: vi.fn(() => e2ee),
    sendRequest: vi.fn(async (event: string, _data: Record<string, boolean | string>) => {
      const answer = reply?.(event)
      const isView = event === 'stt:get_state' || event === 'stt:voice'
      return answer === undefined && isView ? AVAILABLE : answer
    }),
    on: vi.fn(),
    off: vi.fn(),
  }
}

function memoryStorage(initial: Record<string, string> = {}) {
  const values = new Map(Object.entries(initial))
  return {
    values,
    getItem: (key: string) => values.get(key) ?? null,
    setItem: (key: string, value: string) => void values.set(key, value),
    removeItem: (key: string) => void values.delete(key),
  }
}

function deferred() {
  let resolve!: () => void
  const promise = new Promise<void>((resolvePromise) => {
    resolve = resolvePromise
  })
  return { promise, resolve }
}

const mountedApps: ReturnType<typeof createApp>[] = []

interface MountOptions {
  storage?: ReturnType<typeof memoryStorage>
  now?: () => number
  name?: string | null
}

function mountCaptions(
  sfuClient: ReturnType<typeof createSfuClient>,
  { storage = memoryStorage(), now = () => 100_000, name = null }: MountOptions = {},
) {
  let captions!: ReturnType<typeof useCaptions>
  const app = createApp({
    setup() {
      captions = useCaptions({
        sfuClient: fromPartial(sfuClient),
        meetingId: 'abc',
        currentUserId: () => 'me',
        currentUserName: () => name,
        storage,
        now,
      })
      return () => null
    },
  })
  app.mount(document.createElement('div'))
  mountedApps.push(app)
  return captions
}

/** Mounted, told by the call server that it can do captions, and reading in the given language. */
async function readingCaptions(
  sfuClient: ReturnType<typeof createSfuClient>,
  language: 'original' | 'de' | null = 'de',
  options: Parameters<typeof mountCaptions>[1] = {},
) {
  const captions = mountCaptions(sfuClient, options)
  await captions.refresh()
  if (language) await captions.selectLanguage(language)
  sfuClient.sendRequest.mockClear()
  return captions
}

function emit(sfuClient: ReturnType<typeof createSfuClient>, event: string, payload: unknown) {
  const handler = sfuClient.on.mock.calls.find(([name]) => name === event)?.[1]
  if (typeof handler !== 'function') throw new Error(`Nobody listens to ${event}`)
  handler(payload)
}

beforeEach(() => vi.clearAllMocks())
afterEach(() => {
  for (const app of mountedApps.splice(0)) app.unmount()
  vi.restoreAllMocks()
})

describe('whether captions are offered', () => {
  it('waits for the call server to say it can do them', async () => {
    const captions = mountCaptions(createSfuClient())
    expect(captions.isAvailable.value).toBe(false)
    await captions.refresh()
    expect(captions.isAvailable.value).toBe(true)
  })

  it.each([
    ['the server has no engine', () => ({ ...AVAILABLE, available: false })],
    [
      'an older server never answers',
      () => {
        throw new SFURequestError('TIMEOUT', 'request timed out')
      },
    ],
  ])('offers nothing when %s', async (_reason, reply) => {
    const captions = mountCaptions(createSfuClient({ reply }))
    await captions.refresh()
    expect(captions.isAvailable.value).toBe(false)
    expect(toast.error).not.toHaveBeenCalled()
  })

  it('asks nothing in an encrypted call', async () => {
    const sfuClient = createSfuClient({ e2ee: true })
    const captions = mountCaptions(sfuClient)
    await captions.refresh()
    expect(sfuClient.sendRequest).not.toHaveBeenCalled()
    expect(captions.isAvailable.value).toBe(false)
  })
})

describe('reading captions in a language', () => {
  it('asks the server for that language, and clears the lines written in another one', async () => {
    const sfuClient = createSfuClient()
    const captions = await readingCaptions(sfuClient, 'de')
    emit(sfuClient, 'stt:segment', {
      segment: { participantId: 'a', text: 'Guten Tag', isFinal: true, timestamp: 't' },
    })
    expect(captions.captionLines.value).toHaveLength(1)

    await captions.selectLanguage('original')

    expect(sfuClient.sendRequest).toHaveBeenCalledWith('stt:toggle', {
      enabled: true,
      language: 'original',
    })
    expect(captions.captionLanguage.value).toBe('original')
    expect(captions.captionLines.value).toEqual([])
  })

  it('turns off', async () => {
    const sfuClient = createSfuClient()
    const captions = await readingCaptions(sfuClient)
    await captions.selectLanguage(null)
    expect(sfuClient.sendRequest).toHaveBeenCalledWith('stt:toggle', { enabled: false })
    expect(captions.isCaptionsEnabled.value).toBe(false)
  })

  it('ends on the last choice when two arrive close together', async () => {
    const first = deferred()
    let toggles = 0
    const sfuClient = createSfuClient({
      reply: (event) => (event === 'stt:toggle' && toggles++ === 0 ? first.promise : undefined),
    })
    const captions = await readingCaptions(sfuClient, null)

    const choosing = captions.selectLanguage('de')
    const changing = captions.selectLanguage('original')
    first.resolve()
    await Promise.all([choosing, changing])

    expect(sfuClient.sendRequest.mock.calls).toEqual([
      ['stt:toggle', { enabled: true, language: 'de' }],
      ['stt:toggle', { enabled: true, language: 'original' }],
    ])
    expect(captions.captionLanguage.value).toBe('original')
  })

  it.each([
    ['refuses', new SFUResponseError('captions unavailable', 'captions_unavailable')],
    ['does not answer', new SFURequestError('TIMEOUT', 'request timed out')],
  ])('says so, and stays off, when the server %s', async (_reason, error) => {
    const sfuClient = createSfuClient({
      reply: (event) => {
        if (event === 'stt:toggle') throw error
      },
    })
    vi.spyOn(console, 'error').mockImplementation(() => {})
    const captions = await readingCaptions(sfuClient, null)

    await captions.selectLanguage('de')

    expect(captions.isCaptionsEnabled.value).toBe(false)
    expect(toast.error).toHaveBeenCalledOnce()
    expect(toast.error).toHaveBeenCalledWith('Could not turn on captions')
  })

  it('keeps the choice when the line drops, for the restoration', async () => {
    const sfuClient = createSfuClient({
      reply: (event) => {
        if (event === 'stt:toggle') throw new SFURequestError('DISCONNECTED', 'connection lost')
      },
    })
    vi.spyOn(console, 'error').mockImplementation(() => {})
    const captions = await readingCaptions(sfuClient, null)
    await captions.selectLanguage('de')
    expect(captions.captionLanguage.value).toBe('de')
    expect(toast.error).not.toHaveBeenCalled()
  })

  it('maintains bounded caption lines from valid segments', async () => {
    const sfuClient = createSfuClient()
    const captions = await readingCaptions(sfuClient)
    const segment = (participantId: string, text: string, isFinal = false) =>
      emit(sfuClient, 'stt:segment', {
        segment: { participantId, text, isFinal, timestamp: '2026-09-19T00:00:00Z' },
      })

    emit(sfuClient, 'stt:segment', { segment: { participantId: 'speaker-1', text: 42 } })
    expect(captions.captionLines.value).toEqual([])

    segment('speaker-1', 'draft')
    const initialDraftId = captions.captionLines.value[0]?.id
    segment('speaker-2', 'other draft')
    segment('speaker-1', 'replacement')
    expect(captions.captionLines.value[0]?.id).toBe(initialDraftId)
    expect(
      captions.captionLines.value.map(({ participantId, text }) => [participantId, text]),
    ).toEqual([
      ['speaker-1', 'replacement'],
      ['speaker-2', 'other draft'],
    ])
    segment('speaker-1', 'final', true)
    segment('speaker-2', '', true)
    expect(captions.captionLines.value).toEqual([
      expect.objectContaining({ id: initialDraftId, text: 'final', isFinal: true }),
    ])

    for (let index = 0; index <= 50; index++) {
      segment(`speaker-${index + 10}`, `line-${index}`, true)
    }
    expect(captions.captionLines.value).toHaveLength(50)
    expect(captions.captionLines.value.at(-1)?.text).toBe('line-50')
  })

  it('writes nothing for somebody who reads no captions', async () => {
    const sfuClient = createSfuClient()
    const captions = await readingCaptions(sfuClient, null)
    emit(sfuClient, 'stt:segment', {
      segment: { participantId: 'a', text: 'late', isFinal: true, timestamp: 't' },
    })
    expect(captions.captionLines.value).toEqual([])
  })
})

describe('the answer for one’s own voice', () => {
  const on = {
    active: true,
    startedBy: 'Marc Dupuis',
    voices: [],
    working: true,
    session: 'first',
  }

  it('is asked of everybody once somebody reads captions, and reading is not a yes', async () => {
    const sfuClient = createSfuClient()
    const captions = await readingCaptions(sfuClient, 'de')
    expect(captions.isAsked.value).toBe(false)
    emit(sfuClient, 'stt:state', on)
    expect(captions.isAsked.value).toBe(true)
    expect(captions.startedBy.value).toBe('Marc Dupuis')
    expect(sfuClient.sendRequest).not.toHaveBeenCalledWith('stt:voice', expect.anything())
  })

  it.each([
    [true, 'allowed', 'unanswered'],
    [false, 'refused', 'refused'],
  ] as const)('sends %s; only a no outlives the page', async (allowed, kept, reloaded) => {
    const sfuClient = createSfuClient()
    const storage = memoryStorage()
    const captions = await readingCaptions(sfuClient, null, { storage })
    emit(sfuClient, 'stt:state', on)

    await captions.answerVoice(allowed)

    expect(sfuClient.sendRequest).toHaveBeenCalledWith('stt:voice', { allowed })
    expect(captions.voice.value).toBe(kept)
    expect(captions.isAsked.value).toBe(false)

    const afterReload = await readingCaptions(createSfuClient(), null, { storage })
    expect(afterReload.voice.value).toBe(reloaded)
  })

  it('asks again when a yes did not reach the call', async () => {
    const sfuClient = createSfuClient({
      reply: (event) => {
        if (event === 'stt:voice') throw new SFURequestError('TIMEOUT', 'request timed out')
      },
    })
    vi.spyOn(console, 'error').mockImplementation(() => {})
    const storage = memoryStorage()
    const captions = await readingCaptions(sfuClient, null, { storage })
    emit(sfuClient, 'stt:state', on)
    await captions.answerVoice(true)
    expect(captions.isAsked.value).toBe(true)
    expect(toast.error).toHaveBeenCalledOnce()
    expect(storage.values.size).toBe(0)
  })

  it('gives a yes again when the server lost it, without a storm of requests', async () => {
    const sfuClient = createSfuClient()
    let time = 100_000
    const captions = await readingCaptions(sfuClient, null, { now: () => time })
    await captions.answerVoice(true)
    sfuClient.sendRequest.mockClear()
    time += 6_000
    emit(sfuClient, 'stt:state', on)
    emit(sfuClient, 'stt:state', on)
    expect(sfuClient.sendRequest.mock.calls).toEqual([
      ['stt:voice', { allowed: true, session: 'first' }],
    ])

    time += 6_000
    emit(sfuClient, 'stt:state', { ...on, voices: ['me'] })
    expect(sfuClient.sendRequest).toHaveBeenCalledOnce()
  })

  it('asks again when captions stopped and came back: an old yes is not given again', async () => {
    const sfuClient = createSfuClient()
    let time = 100_000
    const captions = await readingCaptions(sfuClient, null, { now: () => time })
    await captions.answerVoice(true)
    sfuClient.sendRequest.mockClear()
    time += 60_000
    emit(sfuClient, 'stt:state', { ...on, active: false })
    expect(captions.isAsked.value).toBe(false)
    emit(sfuClient, 'stt:state', { ...on, session: 'second' })
    expect(captions.isAsked.value).toBe(true)
    expect(sfuClient.sendRequest).not.toHaveBeenCalled()
  })

  it('asks again when the server says the captions of the yes are over', async () => {
    let isOver = false
    const sfuClient = createSfuClient({
      reply: (event) => {
        if (isOver && event === 'stt:voice') throw new SFUResponseError('session_over')
      },
    })
    const captions = await readingCaptions(sfuClient, null)
    await captions.answerVoice(true)
    isOver = true
    await captions.restoreCaptionSubscription()
    expect(captions.voice.value).toBe('unanswered')
  })

  it('does not tell somebody who comes back that they turned captions on themselves', async () => {
    const sfuClient = createSfuClient()
    const captions = mountCaptions(sfuClient, { name: 'Marc Dupuis' })
    await captions.refresh()
    emit(sfuClient, 'stt:state', { ...on, startedBy: 'Marc Dupuis' })
    expect(captions.startedBy.value).toBeNull()
    emit(sfuClient, 'stt:state', { ...on, startedBy: 'Ana Rossi' })
    expect(captions.startedBy.value).toBe('Ana Rossi')
  })

  it('asks again who left the call and came back, never who said no', async () => {
    const captions = await readingCaptions(createSfuClient(), null)
    await captions.answerVoice(true)
    captions.reset()
    expect(captions.voice.value).toBe('unanswered')
    await captions.answerVoice(false)
    captions.reset()
    expect(captions.voice.value).toBe('refused')
  })

  it('never gives a no again as a yes', async () => {
    const sfuClient = createSfuClient()
    const storage = memoryStorage({ 'meet-captions-voice:abc': 'refused' })
    const captions = await readingCaptions(sfuClient, 'de', { storage })
    emit(sfuClient, 'stt:state', on)
    await captions.restoreCaptionSubscription()
    expect(sfuClient.sendRequest).not.toHaveBeenCalledWith('stt:voice', expect.anything())
  })
})

describe('why no caption comes', () => {
  const state = { active: true, startedBy: 'Marc Dupuis', voices: ['a'], working: true }

  it.each([
    ['nobody has agreed yet', { ...state, voices: [] }, 'waiting'],
    ['the engines do not answer', { ...state, working: false }, 'trouble'],
    ['a voice is captioned', state, null],
  ])('is said to a reader when %s', async (_reason, payload, notice) => {
    const sfuClient = createSfuClient()
    const captions = await readingCaptions(sfuClient, 'de')
    emit(sfuClient, 'stt:state', payload)
    expect(captions.notice.value).toBe(notice)
  })

  it('is not said to somebody who reads no captions', async () => {
    const sfuClient = createSfuClient()
    const captions = await readingCaptions(sfuClient, null)
    emit(sfuClient, 'stt:state', { ...state, voices: [], working: false })
    expect(captions.notice.value).toBeNull()
  })
})

describe('hearing the translation', () => {
  const segment = (participantId: string, translated: boolean, text = 'Bonjour') => ({
    segment: { participantId, text, isFinal: true, translated, timestamp: 't' },
  })

  async function hearing(
    reading: 'original' | 'de' | null = null,
    reply: Reply = () => WITH_VOICE,
  ) {
    const sfuClient = createSfuClient({ reply })
    const captions = await readingCaptions(sfuClient, reading)
    await captions.hear('fr')
    return { sfuClient, captions }
  }

  it('is offered only by a call server that has a voice', async () => {
    const captions = mountCaptions(createSfuClient())
    await captions.refresh()
    expect(captions.canHear.value).toBe(false)
    const speaking = mountCaptions(createSfuClient({ reply: () => WITH_VOICE }))
    await speaking.refresh()
    expect(speaking.canHear.value).toBe(true)
  })

  it('asks for the voice, and writes the text in the same language', async () => {
    const { sfuClient, captions } = await hearing('de')
    expect(sfuClient.sendRequest.mock.calls).toEqual([
      ['stt:toggle', { enabled: true, language: 'fr', hears: true }],
    ])
    expect(captions.hearingLanguage.value).toBe('fr')
    expect(captions.captionLanguage.value).toBe('fr')
  })

  it.each([
    ['the language read before', 'de', { enabled: true, language: 'de' }],
    ['nothing when nothing was read', null, { enabled: false }],
  ] as const)('gives back %s when it stops', async (_what, reading, request) => {
    const { sfuClient, captions } = await hearing(reading)
    await captions.hear(null)
    expect(sfuClient.sendRequest).toHaveBeenLastCalledWith('stt:toggle', request)
    expect(captions.hearingLanguage.value).toBeNull()
    expect(captions.captionLanguage.value).toBe(reading)
  })

  it('hides the text without stopping the voice, and keeps it hidden in another language', async () => {
    const { sfuClient, captions } = await hearing()
    sfuClient.sendRequest.mockClear()
    await captions.selectLanguage(null)
    expect(sfuClient.sendRequest).not.toHaveBeenCalled()
    expect([captions.captionLanguage.value, captions.hearingLanguage.value]).toEqual([null, 'fr'])
    emit(sfuClient, 'stt:segment', segment('a', true))
    expect(captions.captionLines.value).toEqual([])

    await captions.hear('it')
    expect([captions.captionLanguage.value, captions.hearingLanguage.value]).toEqual([null, 'it'])
    await captions.selectLanguage('it')
    expect(captions.captionLanguage.value).toBe('it')
  })

  it('knows who has to be turned down: the last words of the person were translated', async () => {
    const { sfuClient, captions } = await hearing()
    emit(sfuClient, 'stt:segment', segment('ana', true))
    emit(sfuClient, 'stt:segment', segment('ben', false))
    expect([...captions.translatedVoices.value]).toEqual(['ana'])
    emit(sfuClient, 'stt:segment', segment('ana', false))
    expect([...captions.translatedVoices.value]).toEqual([])
  })

  it('leaves the text, and says so, when the server no longer has a voice', async () => {
    const { captions } = await hearing(null, (event) =>
      event === 'stt:toggle' ? { ...WITH_VOICE, hears: false } : WITH_VOICE,
    )
    expect([captions.captionLanguage.value, captions.hearingLanguage.value]).toEqual(['fr', null])
    expect(toast.error).toHaveBeenCalledWith('Could not turn on the translation')
  })

  it('goes back to what was read when the server refuses', async () => {
    vi.spyOn(console, 'error').mockImplementation(() => {})
    let refuses = false
    const sfuClient = createSfuClient({
      reply: () => {
        if (refuses) throw new SFUResponseError('rate limited', 'rate_limited')
        return WITH_VOICE
      },
    })
    const captions = await readingCaptions(sfuClient, 'de')
    refuses = true
    await captions.hear('fr')
    expect([captions.captionLanguage.value, captions.hearingLanguage.value]).toEqual(['de', null])
    expect(toast.error).toHaveBeenCalledWith('Could not turn on the translation')
  })

  it('is asked again after a reconnection, with the voice each person chose', async () => {
    setTranslatedVoice('woman')
    const { sfuClient, captions } = await hearing()
    await captions.answerVoice(true, 'man')
    expect(sfuClient.sendRequest).toHaveBeenLastCalledWith('stt:voice', {
      allowed: true,
      spokenBy: 'man',
    })
    sfuClient.sendRequest.mockClear()
    await captions.restoreCaptionSubscription()
    expect(sfuClient.sendRequest.mock.calls).toEqual([
      ['stt:voice', { allowed: true, session: 'first', spokenBy: 'man' }],
      ['stt:toggle', { enabled: true, language: 'fr', hears: true }],
    ])
    setTranslatedVoice('woman')
  })

  it.each([
    ['the engines do not answer', { working: false }, 'hearing-trouble'],
    ['nobody has agreed yet', { voices: [] }, 'hearing-waiting'],
    ['the voice does not answer', { speech: 'silent' }, 'voice-trouble'],
    ['all is well', {}, null],
  ])('says why nothing is heard, the text hidden or not: %s', async (_what, state, notice) => {
    const { sfuClient, captions } = await hearing()
    await captions.selectLanguage(null)
    emit(sfuClient, 'stt:state', { ...WITH_VOICE, active: true, voices: ['a'], ...state })
    expect(captions.notice.value).toBe(notice)
  })

  it('stops at once in an encrypted call', async () => {
    const { sfuClient, captions } = await hearing()
    await captions.selectLanguage(null)
    sfuClient.sendRequest.mockClear()
    captions.disableCaptionsForE2EE()
    expect(captions.hearingLanguage.value).toBeNull()
    expect(sfuClient.sendRequest).toHaveBeenCalledWith('stt:toggle', { enabled: false })
  })

  it('tells the others that it was started to hear', async () => {
    const { sfuClient, captions } = await hearing()
    emit(sfuClient, 'stt:state', { ...WITH_VOICE, active: true, startedToHear: true })
    expect(captions.isStartedToHear.value).toBe(true)
  })
})

describe('after a reconnection', () => {
  it('sends the language and the yes again', async () => {
    const sfuClient = createSfuClient()
    const captions = await readingCaptions(sfuClient, 'de')
    await captions.answerVoice(true)
    sfuClient.sendRequest.mockClear()

    expect(await captions.restoreCaptionSubscription()).toBe(true)

    expect(sfuClient.sendRequest.mock.calls).toEqual([
      ['stt:voice', { allowed: true, session: 'first' }],
      ['stt:toggle', { enabled: true, language: 'de' }],
    ])
  })

  it.each([
    ['captions are off', null, true, false],
    ['signaling is disconnected', 'de', false, false],
    ['the call is encrypted', 'de', true, true],
  ] as const)('sends nothing when %s', async (_reason, language, connected, e2ee) => {
    const sfuClient = createSfuClient()
    const captions = await readingCaptions(sfuClient, language)
    sfuClient.isConnected.mockReturnValue(connected)
    sfuClient.isE2EERequired.mockReturnValue(e2ee)

    expect(await captions.restoreCaptionSubscription()).toBe(false)

    expect(sfuClient.sendRequest).not.toHaveBeenCalled()
    expect(captions.isCaptionsEnabled.value).toBe(false)
  })

  it('turns captions off when the server no longer takes them', async () => {
    let refuses = false
    const sfuClient = createSfuClient({
      reply: () => {
        if (refuses) throw new SFUResponseError('captions unavailable', 'captions_unavailable')
      },
    })
    vi.spyOn(console, 'error').mockImplementation(() => {})
    const captions = await readingCaptions(sfuClient, 'de')
    refuses = true
    expect(await captions.restoreCaptionSubscription()).toBe(false)
    expect(captions.isCaptionsEnabled.value).toBe(false)
  })
})

describe('an encrypted call', () => {
  it('stops the captions at once, tells the server once, and handles its refusal', async () => {
    const error = new SFURequestError('DISCONNECTED', 'connection lost')
    let encrypted = false
    const sfuClient = createSfuClient({
      reply: () => {
        if (encrypted) throw error
      },
    })
    vi.spyOn(console, 'error').mockImplementation(() => {})
    const captions = await readingCaptions(sfuClient, 'de')
    encrypted = true

    document.dispatchEvent(new CustomEvent('meet:e2ee-host-enabled'))
    captions.disableCaptionsForE2EE()
    await vi.waitFor(() => expect(console.error).toHaveBeenCalled())

    expect(sfuClient.sendRequest).toHaveBeenCalledOnce()
    expect(captions.isAvailable.value).toBe(false)
    expect(captions.isCaptionsEnabled.value).toBe(false)
    expect(console.error).toHaveBeenCalledWith('Failed to clean up captions for E2EE:', error)
  })

  it('does not give an earlier yes to an encrypted call', async () => {
    const sfuClient = createSfuClient()
    const captions = await readingCaptions(sfuClient, null)
    await captions.answerVoice(true)
    sfuClient.sendRequest.mockClear()
    captions.disableCaptionsForE2EE()
    emit(sfuClient, 'stt:state', { ...AVAILABLE, active: true, startedBy: 'Marc' })
    expect(sfuClient.sendRequest).not.toHaveBeenCalled()
  })

  it('does not come back when an earlier choice is answered late', async () => {
    const answer = deferred()
    const sfuClient = createSfuClient({
      reply: (event) => (event === 'stt:toggle' ? answer.promise : undefined),
    })
    const captions = await readingCaptions(sfuClient, null)
    const choosing = captions.selectLanguage('de')
    captions.disableCaptionsForE2EE()
    answer.resolve()
    await choosing
    expect(captions.isCaptionsEnabled.value).toBe(false)
    emit(sfuClient, 'stt:state', { active: true, startedBy: 'Marc', voices: [], working: true })
    expect(captions.isAsked.value).toBe(false)
  })
})
