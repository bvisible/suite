//// Neoffice — added file (no upstream equivalent): the translation said in one's ear, phrase after phrase.
import { fromPartial } from '@total-typescript/shoehorn'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'

import { TranslatedVoicePlayer } from '../translatedVoicePlayer'

class FakeSource {
  buffer: { duration: number } | null = null
  onended: (() => void) | null = null
  startedAt: number | null = null
  isStopped = false
  connect() {}
  start(at: number) {
    this.startedAt = at
  }
  stop() {
    this.isStopped = true
  }
}

class FakeContext {
  currentTime = 10
  state = 'running'
  sources: FakeSource[] = []
  resume = vi.fn(async () => {})
  close = vi.fn(async () => {})
  createMediaStreamDestination() {
    return { stream: null }
  }
  createBuffer(_channels: number, length: number, rate: number) {
    return { duration: length / rate, copyToChannel: () => {} }
  }
  createBufferSource() {
    const source = new FakeSource()
    this.sources.push(source)
    return source
  }
}

/** A piece of this many seconds. */
const sound = (seconds: number) => new Int16Array(seconds * 16_000).fill(1_000)
const SILENCE = new Int16Array(0)

let context: FakeContext
let speakers: (string | null)[]
let output: HTMLAudioElement
let player: TranslatedVoicePlayer

beforeEach(() => {
  vi.useFakeTimers()
  context = new FakeContext()
  speakers = []
  output = document.createElement('audio')
  output.play = vi.fn(async () => {})
  output.setSinkId = vi.fn(async () => {})
  player = new TranslatedVoicePlayer({
    onSpeaker: (participantId) => speakers.push(participantId),
    createContext: () => fromPartial(context),
    createOutput: () => output,
  })
  player.open('headset')
})

afterEach(() => {
  player.close()
  vi.useRealTimers()
})

const take = (participantId: string, phrase: number, audio: Int16Array, last = false) =>
  player.take({ participantId, phrase, audio, last })

describe('TranslatedVoicePlayer', () => {
  it('comes out of the loudspeaker the person chose', () => {
    expect(output.setSinkId).toHaveBeenCalledWith('headset')
    expect(output.isConnected).toBe(true)
  })

  it('plays the pieces of a phrase without a hole, after a short lead', () => {
    take('ana', 1, sound(0.5))
    take('ana', 1, sound(0.25))
    take('ana', 1, sound(0.25))
    expect(context.sources.map((source) => source.startedAt)).toEqual([10.1, 10.6, 10.85])
  })

  it('reads the sound wherever it lies in what the network gave', () => {
    const received = new Uint8Array(3 + 16_000)
    player.take({
      participantId: 'ana',
      phrase: 1,
      audio: received.subarray(2, 2 + 16_000),
      last: false,
    })
    expect(context.sources[0].buffer?.duration).toBe(0.5)
  })

  it('names the person whose words are heard, not the one whose words arrive', () => {
    take('ana', 1, sound(1))
    take('ana', 1, SILENCE, true)
    take('ben', 2, sound(1))
    expect(speakers).toEqual(['ana'])
    context.sources[0].onended?.()
    expect(speakers).toEqual(['ana', 'ben'])
    take('ben', 2, SILENCE, true)
    context.sources[1].onended?.()
    expect(speakers).toEqual(['ana', 'ben', null])
  })

  it('says nothing more of a person who took their voice back, and goes on with the others', () => {
    take('ana', 1, sound(1), true)
    take('ben', 2, sound(1), true)
    player.drop('ana')
    expect(context.sources.map((source) => source.isStopped)).toEqual([true, false])
    expect(speakers).toEqual(['ana', 'ben'])
  })

  it('makes room when the end of a phrase never comes', () => {
    take('ana', 1, sound(1))
    context.sources[0].onended?.()
    expect(speakers).toEqual(['ana'])
    vi.advanceTimersByTime(9_000)
    expect(speakers).toEqual(['ana', null])
  })

  it('leaves out a phrase that would be heard long after it was read', () => {
    take('ana', 1, sound(6), true)
    take('ben', 2, sound(1), true)
    expect(context.sources).toHaveLength(1)
    context.sources[0].onended?.()
    expect(speakers).toEqual(['ana', null])
  })

  it('wakes the sound a phone put to sleep', () => {
    context.state = 'interrupted'
    take('ana', 1, sound(1))
    expect(context.resume).toHaveBeenCalled()
  })

  it('is silent at once when it closes', () => {
    take('ana', 1, sound(1))
    player.close()
    expect(context.sources[0].isStopped).toBe(true)
    expect(context.close).toHaveBeenCalled()
    expect(output.isConnected).toBe(false)
    expect(speakers).toEqual(['ana', null])
    take('ana', 1, sound(1))
    expect(context.sources).toHaveLength(1)
  })
})
