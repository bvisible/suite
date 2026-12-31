import { createPinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createApp, h, nextTick, reactive, type App } from 'vue'

import MeetingToolbar from './MeetingToolbar.vue'

const device = vi.hoisted(() => ({ canScreenShare: true }))
const empty = vi.hoisted(() => ({ inheritAttrs: false, setup: () => () => null }))

vi.mock('../utils/device', () => ({
  canScreenShare: () => device.canScreenShare,
  getPlatform: () => 'linux',
}))
vi.mock('../composables/useResponsiveGrid', async () => {
  const { ref } = await import('vue')
  return { useResponsiveGrid: () => ({ isMobile: ref(false) }) }
})
vi.mock('frappe-ui', async () => {
  const { h } = await import('vue')
  return {
    Button: {
      inheritAttrs: false,
      props: ['label', 'disabled'],
      emits: ['click'],
      setup:
        (
          props: { label?: string; disabled?: boolean },
          {
            attrs,
            emit,
            slots,
          }: {
            attrs: object
            emit: (e: 'click', ev: MouseEvent) => void
            slots: { icon?: () => unknown }
          },
        ) =>
        () =>
          h(
            'button',
            {
              ...attrs,
              type: 'button',
              disabled: props.disabled || undefined,
              onClick: (event: MouseEvent) => {
                if (!props.disabled) emit('click', event)
              },
            },
            [slots.icon?.(), props.label],
          ),
    },
    Dropdown: {
      inheritAttrs: false,
      props: ['options', 'open'],
      emits: ['update:open'],
      setup(
        props: {
          options?: Array<{ label: string; disabled?: boolean; onClick?: () => void }>
          open?: boolean
        },
        {
          slots,
          emit,
        }: { slots: { default?: () => unknown }; emit: (e: 'update:open', open: boolean) => void },
      ) {
        return () => {
          menus.options = [...menus.options, ...(props.options ?? [])] //// Neoffice — see above
          return h('div', [
            h('div', { onClickCapture: () => emit('update:open', !props.open) }, slots.default?.()),
            ...(props.options ?? []).map((option) =>
              h(
                'button',
                {
                  type: 'button',
                  disabled: option.disabled,
                  onClick: () => {
                    emit('update:open', false)
                    option.onClick?.()
                  },
                },
                option.label,
              ),
            ),
          ])
        } //// Neoffice — closes the function above, which upstream writes as one expression
      },
    },
    Dialog: empty,
  }
})
vi.mock('./MeetingInfoPopover.vue', () => ({ default: empty }))
vi.mock('./MeetingInfoContent.vue', () => ({ default: empty }))
vi.mock('./ReactionPicker.vue', async () => {
  const { h } = await import('vue')
  return {
    default: {
      inheritAttrs: false,
      setup:
        (_props: unknown, { slots }: { slots: { trigger?: () => unknown } }) =>
        () =>
          h('div', slots.trigger?.()),
    },
  }
})
vi.mock('./settings/SettingsDialog.vue', () => ({ default: empty }))

//// Neoffice — one entry of a menu, as the tests below read it
interface MenuEntry {
  label?: string
  group?: string
  selected?: boolean
  switchValue?: boolean
  options?: MenuEntry[]
  submenu?: MenuEntry[]
  onClick?: (value?: boolean) => void
}

interface MenuLog {
  options: MenuEntry[]
}

interface ToolbarProps {
  isChatOpen: boolean
  isMicOn: boolean
  isCameraOn: boolean
  isScreenSharing: boolean
  areCaptionsAvailable: boolean
  canShareDocument: boolean
  focused: boolean
  headerHeld: boolean
  //// Neoffice — the captions of our call server: the language read, and the answer for one's own voice
  captionLanguage?: string | null
  captionVoice?: boolean | null
  canHearTranslation?: boolean
  hearingLanguage?: string | null
  translatedVoice?: string
}

let app: App | null = null
let root: HTMLElement | null = null
let emitted: string[] = []
//// Neoffice — the options the menus were given, to read a submenu the stand-in of Dropdown does not draw
const menus = vi.hoisted((): MenuLog => ({ options: [] }))

beforeEach(() => {
  device.canScreenShare = true
  emitted = []
  menus.options = [] //// Neoffice — see above
})

afterEach(() => {
  app?.unmount()
  app = null
  root?.remove()
  root = null
  document.body
    .querySelectorAll('[data-content-share], [data-content-share-document]')
    .forEach((element) => element.remove())
  vi.useRealTimers()
})

function mountToolbar(overrides: Partial<ToolbarProps> = {}) {
  const props = reactive<ToolbarProps>({
    isChatOpen: false,
    isMicOn: true,
    isCameraOn: true,
    isScreenSharing: false,
    areCaptionsAvailable: false,
    canShareDocument: false,
    focused: false,
    headerHeld: false,
    ...overrides,
  })
  const host = document.createElement('div')
  document.body.append(host)
  root = host
  app = createApp({
    setup: () => () =>
      h(MeetingToolbar, {
        ...props,
        'onToggle-screen-share': () => emitted.push('toggle-screen-share'),
        onShareDocument: () => emitted.push('share-document'),
        //// Neoffice — the captions of our call server
        'onToggle-captions': (language?: string | null) => emitted.push(`captions:${language}`),
        'onAnswer-caption-voice': (allowed: boolean, voice?: string) =>
          emitted.push(voice ? `voice:${allowed}:${voice}` : `voice:${allowed}`),
        'onHear-translation': (language: string | null) => emitted.push(`hear:${language}`),
        'onVisibility-change': (visible: boolean) => emitted.push(`visibility:${visible}`),
      }),
  })
  app.use(createPinia())
  app.mount(host)
  return { root: host, props }
}

function isHidden(host: HTMLElement) {
  const toolbar = host.querySelector<HTMLElement>('[role="toolbar"]')
  const wrapper = toolbar?.parentElement?.parentElement
  if (!wrapper) throw new Error('The toolbar is missing')
  return wrapper.classList.contains('h-0')
}

function button(host: HTMLElement, label: string) {
  const found = [...host.querySelectorAll<HTMLButtonElement>('button')].find(
    (element) => element.textContent?.trim() === label,
  )
  if (!found) throw new Error(`No button named ${label}`)
  return found
}

describe('the meeting toolbar while presenting', () => {
  it('keeps Share a file beside Stop sharing screen while the screen is shared', () => {
    const { root: host } = mountToolbar({ canShareDocument: true, isScreenSharing: true })
    const labels = [...host.querySelectorAll('button')].map((element) =>
      element.textContent?.trim(),
    )
    expect(labels).toContain('Stop sharing screen')
    expect(labels).toContain('Share a file')
    expect(labels).not.toContain('Toggle screen share')
    expect(labels.indexOf('Stop sharing screen')).toBeLessThan(labels.indexOf('Share a file'))

    button(host, 'Stop sharing screen').click()
    button(host, 'Share a file').click()
    expect(emitted).toEqual(['toggle-screen-share', 'share-document'])
  })
})

const MENUS: ReadonlyArray<readonly [string, Partial<ToolbarProps>]> = [
  ['More options', {}],
  ['Present', { canShareDocument: true, isScreenSharing: true }],
]

describe('revealing the toolbar in focus mode', () => {
  it('stays up when the pointer leaves but keyboard focus is still inside, and hides after focus leaves', async () => {
    vi.useFakeTimers()
    const { root: host } = mountToolbar({ focused: true })
    const toolbar = host.querySelector<HTMLElement>('[role="toolbar"]')!
    const first = toolbar.querySelector('button')!
    await vi.advanceTimersByTimeAsync(3000)
    expect(isHidden(host)).toBe(true)

    toolbar.dispatchEvent(new MouseEvent('mouseenter'))
    await nextTick()
    expect(isHidden(host)).toBe(false)

    first.dispatchEvent(new FocusEvent('focusin', { bubbles: true }))
    await nextTick()
    toolbar.dispatchEvent(new MouseEvent('mouseleave'))
    await vi.advanceTimersByTimeAsync(3000)
    expect(isHidden(host)).toBe(false)

    first.dispatchEvent(new FocusEvent('focusout', { bubbles: true, relatedTarget: document.body }))
    await vi.advanceTimersByTimeAsync(3000)
    expect(isHidden(host)).toBe(true)
  })

  it.each(MENUS)('stays up while the %s menu is open', async (label, overrides) => {
    vi.useFakeTimers()
    const { root: host } = mountToolbar({ focused: true, ...overrides })
    button(host, label).click()
    await nextTick()
    await vi.advanceTimersByTimeAsync(3000)
    expect(isHidden(host)).toBe(false)

    button(host, label).click()
    await nextTick()
    await vi.advanceTimersByTimeAsync(3000)
    expect(isHidden(host)).toBe(true)
  })

  it('stays up while the header is held', async () => {
    vi.useFakeTimers()
    const { root: host, props } = mountToolbar({ focused: true })
    await vi.advanceTimersByTimeAsync(3000)
    expect(isHidden(host)).toBe(true)

    props.headerHeld = true
    await nextTick()

    expect(isHidden(host)).toBe(false)
  })

  it('does not come back for Mod+D or Mod+E while the shared document owns the keyboard', async () => {
    vi.useFakeTimers()
    const { root: host } = mountToolbar({ focused: true })
    const share = document.createElement('div')
    share.dataset.contentShareDocument = 'share-1'
    const outside = document.createElement('button')
    document.body.append(share, outside)
    await vi.advanceTimersByTimeAsync(3000)
    expect(isHidden(host)).toBe(true)

    share.dispatchEvent(new MouseEvent('pointerdown', { bubbles: true }))
    document.body.dispatchEvent(
      new KeyboardEvent('keydown', { key: 'd', ctrlKey: true, bubbles: true }),
    )
    document.body.dispatchEvent(
      new KeyboardEvent('keydown', { key: 'e', ctrlKey: true, bubbles: true }),
    )
    await nextTick()
    expect(isHidden(host)).toBe(true)

    outside.dispatchEvent(new MouseEvent('pointerdown', { bubbles: true }))
    document.body.dispatchEvent(
      new KeyboardEvent('keydown', { key: 'd', ctrlKey: true, bubbles: true }),
    )
    await nextTick()
    expect(isHidden(host)).toBe(false)
    share.remove()
    outside.remove()
  })
})

//// Neoffice — on our call server captions are read in a language: a submenu in place of upstream's switch
describe('the captions of our call server', () => {
  const captions = () => {
    const entry = menus.options.findLast((option) => option.label === 'Captions')
    const flat = (entry?.submenu ?? []).flatMap((option) => option.options ?? [option])
    return { entry, choice: (label: string) => flat.find((option) => option.label === label) }
  }

  it('offers each language under its own name, and ticks the one being read', () => {
    mountToolbar({ areCaptionsAvailable: true, captionLanguage: 'de', captionVoice: null })
    const { entry, choice } = captions()
    expect(entry?.submenu?.map((option) => option.group ?? option.label)).toEqual([
      'Off',
      'As spoken',
      'Translated into',
    ])
    expect(choice('Deutsch')?.selected).toBe(true)
    expect(choice('Off')?.selected).toBe(false)

    choice('Italiano')?.onClick?.()
    choice('As spoken')?.onClick?.()
    choice('Off')?.onClick?.()
    expect(emitted).toEqual(['captions:it', 'captions:original', 'captions:null'])
  })

  it('lets a person take back, or give, their answer once they gave one, by the whole line', () => {
    const line = (captionVoice: boolean, label: string) => {
      mountToolbar({ areCaptionsAvailable: true, captionLanguage: null, captionVoice })
      const voice = captions().choice(label)
      //// a switch in this menu answers on its own button only: a click on its words did nothing
      expect(voice?.switchValue).toBeUndefined()
      voice?.onClick?.()
    }
    line(true, 'Stop captioning what I say')
    line(false, 'Caption what I say')
    expect(emitted).toEqual(['voice:false', 'voice:true'])
  })

  it('is not shown when the server cannot do captions', () => {
    mountToolbar({ areCaptionsAvailable: false, captionLanguage: null, captionVoice: null })
    expect(captions().entry).toBeUndefined()
  })

  it('leaves the switch of the other call path as it is', () => {
    const { root: host } = mountToolbar({ areCaptionsAvailable: true })
    button(host, 'Enable captions').click()
    expect(emitted).toContain('captions:undefined')
  })
})

//// Neoffice — the meeting heard in one's own language, said by our call server
describe('hearing the translation', () => {
  const entryOf = (label: string) => {
    const entry = menus.options.findLast((option) => option.label === label)
    const flat = (entry?.submenu ?? []).flatMap((option) => option.options ?? [option])
    return { entry, choice: (name: string) => flat.find((option) => option.label === name) }
  }
  const HEARING = {
    areCaptionsAvailable: true,
    canHearTranslation: true,
    captionLanguage: 'fr',
    hearingLanguage: 'fr',
    captionVoice: true,
    translatedVoice: 'woman',
  }

  it('is a list of languages of its own, under the captions', () => {
    mountToolbar(HEARING)
    const labels = menus.options.map((option) => option.label)
    expect(labels.indexOf('Hear the translation')).toBe(labels.indexOf('Captions') + 1)
    const { choice } = entryOf('Hear the translation')
    expect(choice('Français')?.selected).toBe(true)
    choice('Deutsch')?.onClick?.()
    choice('Off')?.onClick?.()
    expect(emitted).toEqual(['hear:de', 'hear:null'])
  })

  it('leaves to read only the language that is heard, or nothing', () => {
    mountToolbar(HEARING)
    const { entry, choice } = entryOf('Captions')
    expect(entry?.submenu?.[0].label).toBe('Off')
    expect(entry?.submenu?.[1].options?.map((option) => option.label)).toEqual(['Français'])
    expect(choice('As spoken')).toBeUndefined()
  })

  it('lets a person change the voice that speaks for them, once they said yes', () => {
    mountToolbar(HEARING)
    const { choice } = entryOf('Captions')
    expect(choice('Translated by a woman’s voice')?.selected).toBe(true)
    choice('Translated by a man’s voice')?.onClick?.()
    expect(emitted).toEqual(['voice:true:man'])

    mountToolbar({ ...HEARING, captionVoice: false })
    expect(entryOf('Captions').choice('Translated by a man’s voice')).toBeUndefined()
  })

  it('is not offered by a call server that has no voice', () => {
    mountToolbar({ ...HEARING, canHearTranslation: false, hearingLanguage: null })
    expect(entryOf('Hear the translation').entry).toBeUndefined()
    expect(entryOf('Captions').choice('Translated by a man’s voice')).toBeUndefined()
  })
})
