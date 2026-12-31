//// Neoffice — added file (no upstream equivalent): the card that asks each person whether their voice may be captioned.
import { describe, expect, it, vi } from 'vitest'
import { createApp, nextTick } from 'vue'

import { translationPlugin } from '@/boot/translation'

import { setTranslatedVoice } from '../data/mediaPreferences'
import CaptionConsentCard from './CaptionConsentCard.vue'

//// the suite's stand-in of frappe-ui draws nothing: the choice of a voice is a group of radios, as the real one
vi.mock('frappe-ui', async (importOriginal) => {
  const { defineComponent, h } = await import('vue')
  return {
    ...(await importOriginal<object>()),
    TabButtons: defineComponent({
      props: {
        modelValue: { type: String, default: '' },
        options: { type: Array<{ value: string; label: string }>, default: () => [] },
      },
      emits: ['update:modelValue'],
      setup:
        (props, { emit }) =>
        () =>
          h(
            'div',
            { role: 'radiogroup' },
            props.options.map(({ value, label }) =>
              h(
                'button',
                { role: 'radio', onClick: () => emit('update:modelValue', value) },
                label,
              ),
            ),
          ),
    }),
  }
})

function mount(
  startedBy: string | null = 'Marc Dupuis',
  { isForHearing = false, canBeSaid = false } = {},
) {
  const root = document.createElement('div')
  const answer = vi.fn()
  const app = createApp(CaptionConsentCard, {
    startedBy,
    isForHearing,
    canBeSaid,
    onAnswer: answer,
  })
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
    expect(answer).toHaveBeenLastCalledWith(true, undefined)
    app.unmount()
  })

  it('says that the words are heard too, as soon as the call has a voice', () => {
    const { root, app } = mount('Marc Dupuis', { isForHearing: true, canBeSaid: true })
    expect(root.textContent).toContain('Marc Dupuis turned on the translation')
    expect(root.textContent).toContain('said in another language by an artificial voice')
    app.unmount()
  })

  it('lets the person choose the voice that speaks for them, a woman’s until they do', async () => {
    setTranslatedVoice('woman')
    const { root, app, answer } = mount('Marc Dupuis', { canBeSaid: true })
    const agree = () => root.querySelector<HTMLElement>('[data-testid=caption-agree]')!.click()
    agree()
    expect(answer).toHaveBeenLastCalledWith(true, 'woman')
    const man = [...root.querySelectorAll<HTMLElement>('[data-testid=caption-voice] [role=radio]')]
    man.find((option) => option.textContent?.trim() === 'Man')!.click()
    await nextTick()
    agree()
    expect(answer).toHaveBeenLastCalledWith(true, 'man')
    app.unmount()
  })
})
