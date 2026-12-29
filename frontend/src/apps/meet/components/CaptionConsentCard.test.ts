//// Neoffice — added file (no upstream equivalent): the card that asks each person whether their voice may be captioned.
import { describe, expect, it, vi } from 'vitest'
import { createApp } from 'vue'

import { translationPlugin } from '@/boot/translation'

import CaptionConsentCard from './CaptionConsentCard.vue'

function mount(startedBy: string | null = 'Marc Dupuis') {
  const root = document.createElement('div')
  const answer = vi.fn()
  const app = createApp(CaptionConsentCard, { startedBy, onAnswer: answer })
  app.use(translationPlugin)
  app.mount(root)
  return { root, app, answer }
}

describe('CaptionConsentCard', () => {
  it('says who turned captions on, what happens to the voice, and that nothing is recorded', () => {
    const { root, app } = mount()
    expect(root.textContent).toContain('Marc Dupuis turned on captions')
    expect(root.textContent).toContain('what you say is written on the screen')
    expect(root.textContent).toContain('Nothing is recorded')
    app.unmount()
  })

  it('names nobody to the person who turned them on', () => {
    const { root, app } = mount(null)
    expect(root.querySelector('[data-testid=caption-consent-title]')?.textContent?.trim()).toBe(
      'Captions are on',
    )
    app.unmount()
  })

  it('gives yes and no the same weight, and answers with what was pressed', () => {
    const { root, app, answer } = mount()
    const yes = root.querySelector<HTMLElement>('[data-testid=caption-agree]')!
    const no = root.querySelector<HTMLElement>('[data-testid=caption-decline]')!
    expect(yes.getAttribute('variant')).toBe(no.getAttribute('variant'))
    expect(yes.getAttribute('size')).toBe(no.getAttribute('size'))
    no.click()
    expect(answer).toHaveBeenLastCalledWith(false)
    yes.click()
    expect(answer).toHaveBeenLastCalledWith(true)
    app.unmount()
  })
})
