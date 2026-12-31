//// Neoffice — added file (no upstream equivalent): the pill that says a meeting is heard in another language.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createApp, nextTick } from 'vue'

import { translationPlugin } from '@/boot/translation'

import { realVoiceLevel, setRealVoiceLevel } from '../data/mediaPreferences'
import HearingPill from './HearingPill.vue'

//// the suite's stand-in of frappe-ui draws nothing: the popover opens on its trigger, as the real one
vi.mock('frappe-ui', async () => {
  const { defineComponent, h, ref } = await import('vue')
  return {
    Button: defineComponent({
      props: { label: { type: String, default: '' } },
      setup: (props) => () => h('button', props.label),
    }),
    Popover: defineComponent({
      setup(_props, { slots }) {
        const isOpen = ref(false)
        return () => [
          h('span', { onClick: () => (isOpen.value = true) }, slots.trigger?.()),
          isOpen.value ? slots.default?.({ close: () => (isOpen.value = false) }) : null,
        ]
      },
    }),
  }
})
const device = vi.hoisted(() => ({ hasVolume: true }))
vi.mock('../utils/media/VideoElementManager', () => ({ canSetVolume: () => device.hasVolume }))

let unmount = () => {}

async function open() {
  const root = document.createElement('div')
  document.body.append(root)
  const stop = vi.fn()
  const leaveFocus = vi.fn()
  const app = createApp(HearingPill, { language: 'fr', onStop: stop, onLeaveFocus: leaveFocus })
  app.use(translationPlugin)
  app.mount(root)
  unmount = () => {
    app.unmount()
    root.remove()
    unmount = () => {}
  }
  const pill = root.querySelector<HTMLElement>('[data-testid=hearing-pill]')!
  pill.click()
  await nextTick()
  await nextTick()
  const card = () => document.querySelector<HTMLElement>('[data-testid=hearing-card]')
  const press = (label: string) =>
    [...card()!.querySelectorAll('button')]
      .find((button) => (button.ariaLabel ?? button.textContent?.trim()) === label)!
      .click()
  return { pill, card, press, stop, leaveFocus }
}

beforeEach(() => {
  device.hasVolume = true
  setRealVoiceLevel(20)
})
afterEach(() => unmount())

describe('HearingPill', () => {
  it('says which language is heard', async () => {
    const { pill } = await open()
    expect(pill.textContent?.trim()).toBe('You hear in French')
  })

  it('sets how loud the real voices stay, five by five, by the buttons or the bar', async () => {
    const { card, press } = await open()
    expect(card()!.textContent).toContain('20 %')
    press('Louder')
    await nextTick()
    expect(card()!.textContent).toContain('25 %')
    press('Quieter')
    await nextTick()
    press('Quieter')
    expect(realVoiceLevel.value).toBe(15)
    const bar = card()!.querySelector('input')!
    bar.value = '0'
    bar.dispatchEvent(new Event('input'))
    await nextTick()
    expect(realVoiceLevel.value).toBe(0)
    expect(bar.getAttribute('aria-valuetext')).toBe('0 %')
  })

  it('has no bar that would do nothing, where a page cannot set a volume', async () => {
    device.hasVolume = false
    const { card } = await open()
    expect(card()!.querySelector('input')).toBeNull()
    expect(card()!.textContent).toContain('the real voice is silent while its translation is said')
  })

  it('hands the focus over when it goes away with it, and leaves it alone otherwise', async () => {
    const elsewhere = await open()
    unmount()
    expect(elsewhere.leaveFocus).not.toHaveBeenCalled()

    const { pill, leaveFocus } = await open()
    pill.focus()
    unmount()
    expect(leaveFocus).toHaveBeenCalledOnce()
  })

  it('stops the translation', async () => {
    const { card, press, stop } = await open()
    press('Stop the translation')
    await nextTick()
    expect(stop).toHaveBeenCalledOnce()
    expect(card()).toBeNull()
  })
})
