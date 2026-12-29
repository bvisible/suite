//// Neoffice — added file (no upstream equivalent): what the captions say when no caption comes.
import { describe, expect, it, vi } from 'vitest'
import { createApp } from 'vue'

import { translationPlugin } from '@/boot/translation'

import CaptionOverlay from './CaptionOverlay.vue'

vi.mock('frappe-ui', () => ({ Avatar: { render: () => null } }))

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

  it('stays out of the way when all is well', () => {
    const { app, shown } = mount({ isCaptionsEnabled: true, notice: null })
    expect(shown).toBe(false)
    app.unmount()
  })
})
