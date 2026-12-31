//// Neoffice — added file (no upstream equivalent): plays the translation the call server says, phrase after phrase.
//// The sound arrives in pieces (16-bit mono at 16 kHz), faster than it is heard: each piece is played right after the
//// one before it. Nothing is kept: a piece is gone once heard.

const SAMPLE_RATE = 16_000
/** The first piece waits this long, so that the next one is there when it ends. */
const LEAD_S = 0.1
/** A new phrase that would be heard later than this is left out: the text is on the screen since long. */
const LATE_S = 5
/** A phrase whose end never came (the engine fell silent) makes room for the next one. */
const STALLED_MS = 7_000

export interface SpeechPiece {
  participantId: string
  /** The number of the phrase: its pieces carry the same one. */
  phrase: number
  audio: ArrayBuffer | ArrayBufferView
  last: boolean
}

interface Phrase {
  participantId: string
  number: number
  sources: Set<AudioBufferSourceNode>
  isComplete: boolean
  isLeftOut: boolean
  heardAt: number
}

interface PlayerDeps {
  /** Whose words are being said now; null between two phrases. */
  onSpeaker: (participantId: string | null) => void
  createContext?: () => AudioContext
  createOutput?: () => HTMLAudioElement
}

export class TranslatedVoicePlayer {
  private context: AudioContext | null = null
  private destination: MediaStreamAudioDestinationNode | null = null
  private output: HTMLAudioElement | null = null
  private phrases: Phrase[] = []
  private speaker: string | null = null
  private playhead = 0
  private watchdog: ReturnType<typeof setInterval> | undefined

  constructor(private deps: PlayerDeps) {}

  /** Called while the click is being handled: a phone lets a page speak only from there. */
  open(speakerId: string): void {
    if (this.context) return
    const context = this.deps.createContext?.() ?? new AudioContext({ sampleRate: SAMPLE_RATE })
    this.context = context
    this.destination = context.createMediaStreamDestination()
    // through an element, like the other voices of the call: it follows the loudspeaker the person chose
    const output = this.deps.createOutput?.() ?? document.createElement('audio')
    output.dataset.translatedVoice = ''
    output.style.display = 'none'
    output.setAttribute('playsinline', '')
    output.srcObject = this.destination.stream
    document.body.append(output)
    this.output = output
    void this.setOutput(speakerId)
    this.wake()
    this.watchdog = setInterval(() => this.dropStalled(), 1_000)
  }

  async setOutput(speakerId: string): Promise<void> {
    if (!speakerId || typeof this.output?.setSinkId !== 'function') return
    try {
      await this.output.setSinkId(speakerId)
    } catch (error) {
      console.warn('Failed to set the speaker of the translation:', error)
    }
  }

  take(piece: SpeechPiece): void {
    if (!this.context) return
    this.wake()
    const phrase = this.phraseOf(piece)
    phrase.heardAt = Date.now()
    const samples = samplesOf(piece.audio)
    if (samples.length && !phrase.isLeftOut) this.play(phrase, samples)
    if (piece.last) phrase.isComplete = true
    this.advance()
  }

  /** This person no longer lets their voice be translated: what was still to be said is not. */
  drop(participantId: string): void {
    this.remove((phrase) => phrase.participantId === participantId)
  }

  /** What was still to be said is not: another language was chosen. */
  clear(): void {
    this.remove(() => true)
  }

  close(): void {
    clearInterval(this.watchdog)
    this.clear()
    if (this.output) {
      this.output.srcObject = null
      this.output.remove()
    }
    void this.context?.close().catch(() => {})
    this.context = null
    this.destination = null
    this.output = null
    this.playhead = 0
  }

  /** A phone call or a locked screen puts the sound to sleep: it starts again by itself. */
  private wake(): void {
    if (this.context && this.context.state !== 'running') {
      void this.context.resume().catch(() => {})
    }
    if (this.output?.paused) {
      void this.output.play().catch((error) => {
        console.warn('The translation is not heard yet:', error)
      })
    }
  }

  private phraseOf({ participantId, phrase: number }: SpeechPiece): Phrase {
    const known = this.phrases.find(
      (phrase) => phrase.participantId === participantId && phrase.number === number,
    )
    if (known) return known
    const phrase: Phrase = {
      participantId,
      number,
      sources: new Set(),
      isComplete: false,
      isLeftOut: this.playhead - this.context!.currentTime > LATE_S,
      heardAt: Date.now(),
    }
    this.phrases.push(phrase)
    return phrase
  }

  private play(phrase: Phrase, samples: Float32Array<ArrayBuffer>): void {
    const context = this.context!
    const buffer = context.createBuffer(1, samples.length, SAMPLE_RATE)
    buffer.copyToChannel(samples, 0)
    const source = context.createBufferSource()
    source.buffer = buffer
    source.connect(this.destination!)
    source.onended = () => {
      phrase.sources.delete(source)
      this.advance()
    }
    phrase.sources.add(source)
    if (this.playhead < context.currentTime) this.playhead = context.currentTime + LEAD_S
    source.start(this.playhead)
    this.playhead += buffer.duration
  }

  /** The phrases heard to their end leave the queue; the first one left is the one being said. */
  private advance(): void {
    this.phrases = this.phrases.filter((phrase) => !phrase.isComplete || phrase.sources.size > 0)
    const speaker = this.phrases.find((phrase) => !phrase.isLeftOut)?.participantId ?? null
    if (speaker === this.speaker) return
    this.speaker = speaker
    this.deps.onSpeaker(speaker)
  }

  private dropStalled(): void {
    const now = Date.now()
    this.remove(
      (phrase) =>
        !phrase.isComplete && phrase.sources.size === 0 && now - phrase.heardAt > STALLED_MS,
    )
  }

  private remove(isGone: (phrase: Phrase) => boolean): void {
    const gone = this.phrases.filter(isGone)
    if (!gone.length) return
    this.phrases = this.phrases.filter((phrase) => !gone.includes(phrase))
    for (const phrase of gone) {
      for (const source of phrase.sources) {
        source.onended = null
        source.stop()
      }
    }
    if (!this.phrases.some((phrase) => phrase.sources.size)) this.playhead = 0
    this.advance()
  }
}

function samplesOf(audio: ArrayBuffer | ArrayBufferView): Float32Array<ArrayBuffer> {
  const bytes = ArrayBuffer.isView(audio)
    ? new DataView(audio.buffer, audio.byteOffset, audio.byteLength)
    : new DataView(audio)
  const samples = new Float32Array(Math.floor(bytes.byteLength / 2))
  for (let index = 0; index < samples.length; index++) {
    samples[index] = bytes.getInt16(index * 2, true) / 32_768
  }
  return samples
}
