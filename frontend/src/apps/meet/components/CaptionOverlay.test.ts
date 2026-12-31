//// Neoffice — added file (no upstream equivalent): what the captions say when no caption comes.
import { describe, expect, it, vi } from 'vitest'
import { createApp, nextTick } from 'vue'

import { translationPlugin } from '@/boot/translation'

import CaptionOverlay from './CaptionOverlay.vue'

vi.mock('frappe-ui', () => ({ Avatar: { render: () => null } }))
const resized = vi.hoisted(() => ({ run: () => {} }))
vi.mock('@vueuse/core', () => ({
  useResizeObserver: (_target: unknown, run: () => void) => (resized.run = run),
}))

function mount(props: { isCaptionsEnabled: boolean; notice?: string | null }) {
  const root = document.createElement('div')
  const app = createApp(CaptionOverlay, props)
  app.use(translationPlugin)
  app.mount(root)
  const overlay = root.querySelector<HTMLElement>('[data-testid=caption-overlay]')!
  return { app, shown: overlay.style.display !== 'none', text: overlay.textContent }
}

describe('CaptionOverlay without a line to show', () => {
  it.each([
    ['waiting', 'when somebody agrees'],
    ['trouble', 'not available right now'],
  ])('says why: %s', (notice, words) => {
    const { app, shown, text } = mount({ isCaptionsEnabled: true, notice })
    expect(shown).toBe(true)
    expect(text).toContain(words)
    app.unmount()
  })

  it.each([
    ['hearing-waiting', 'The translation will start'],
    ['hearing-trouble', 'The translation is not available'],
    ['voice-trouble', 'The translated voice is not available'],
  ])('says it to who only hears, the text hidden: %s', (notice, words) => {
    const { app, shown, text } = mount({ isCaptionsEnabled: false, notice })
    expect(shown).toBe(true)
    expect(text).toContain(words)
    app.unmount()
  })

  it('stays out of the way when all is well', () => {
    const { app, shown } = mount({ isCaptionsEnabled: true, notice: null })
    expect(shown).toBe(false)
    app.unmount()
  })
})

describe('CaptionOverlay when the screen changes size', () => {
  const line = {
    id: '1',
    participantId: 'a',
    participantName: 'Ana',
    text: 'Bonjour',
    isFinal: true,
  }

  it.each([
    ['keeps the last line in sight', 100, 300],
    ['leaves alone somebody who scrolled back', 20, 20],
  ])('%s', async (_what, scrollTop, expected) => {
    const root = document.createElement('div')
    const app = createApp(CaptionOverlay, { isCaptionsEnabled: true, lines: [line] })
    app.use(translationPlugin)
    app.mount(root)
    await nextTick()
    const box = root.querySelector<HTMLElement>('.caption-scrollbar-hidden')!
    let height = 200
    Object.defineProperty(box, 'clientHeight', { get: () => 100 })
    Object.defineProperty(box, 'scrollHeight', { get: () => height })
    box.scrollTop = scrollTop
    box.dispatchEvent(new Event('scroll'))

    height = 300 // turned, narrower: the lines wrap
    resized.run()
    expect(box.scrollTop).toBe(expected)
    app.unmount()
  })
})

describe('CaptionOverlay while a translation is said', () => {
  it('marks the last whole phrase of that person, not the one being written', () => {
    const line = (id: string, participantId: string, isFinal = true) => ({
      id,
      participantId,
      participantName: participantId,
      text: 'Bonjour',
      isFinal,
    })
    const root = document.createElement('div')
    const app = createApp(CaptionOverlay, {
      isCaptionsEnabled: true,
      lines: [line('1', 'ana'), line('2', 'ana'), line('3', 'ben'), line('4', 'ana', false)],
      translatedVoiceOf: 'ana',
    })
    app.use(translationPlugin)
    app.mount(root)
    const marked = [...root.querySelectorAll('[data-testid=caption-said]')].map(
      (mark) => mark.closest<HTMLElement>('[data-caption-id]')?.dataset.captionId,
    )
    expect(marked).toEqual(['2'])
    app.unmount()
  })
})
