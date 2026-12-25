//// Neoffice — added file (no upstream equivalent): the buttons of a window on a computer. « Add » stayed live while a
//// calendar of Google was read: pressed again, it added the calendar twice (25.12.2026).
import { afterEach, expect, it, vi } from 'vitest'
import { computed, createApp, defineComponent, h, nextTick, ref } from 'vue'

import AdaptiveDialog from './AdaptiveDialog.vue'

vi.mock('@/composables/useScreenSize', async () => {
  const { ref } = await import('vue')
  return { useScreenSize: () => ({ isMobile: ref(false) }) }
})
vi.mock('frappe-ui', async () => {
  const { defineComponent, h } = await import('vue')
  return {
    BottomSheet: { render: () => null },
    Button: defineComponent({
      props: { label: { type: String, default: '' }, loading: Boolean },
      emits: ['click'],
      setup:
        (props, { emit }) =>
        () =>
          h('button', { disabled: props.loading, onClick: () => emit('click') }, props.label),
    }),
    //// As frappe-ui 1.0: without the slot, an action is drawn from the list as it is now, and never busy.
    Dialog: defineComponent({
      props: { open: Boolean, actions: { type: Array, default: () => [] } },
      setup:
        (props, { slots }) =>
        () =>
          props.open &&
          h('div', [
            slots.default?.(),
            slots.actions?.() ??
              //// SAFETY: the actions these tests hand over.
              (props.actions as { label: string; onClick?: () => void }[]).map((action) =>
                h('button', { onClick: () => action.onClick?.() }, action.label),
              ),
          ]),
    }),
  }
})

let unmount: (() => void) | undefined
afterEach(() => unmount?.())

function show(render: (open: { value: boolean }) => ReturnType<typeof h>) {
  const open = ref(true)
  const root = document.body.appendChild(document.createElement('div'))
  const app = createApp(defineComponent({ setup: () => () => render(open) }))
  app.config.globalProperties.__ = (text: string) => text
  app.mount(root)
  unmount = () => {
    app.unmount()
    root.remove()
  }
  const all = () => [...root.querySelectorAll('button')]
  const press = (label: string) =>
    all()
      .find((button) => button.textContent === label)
      ?.click()
  return {
    open,
    press,
    buttons: () => all().map((button) => [button.textContent, button.disabled]),
  }
}

it('shows that an action works, and sends it once however often it is pressed', async () => {
  let answer: () => void = vi.fn()
  const reading = ref(false)
  const add = vi.fn(async () => {
    reading.value = true
    await new Promise<void>((done) => (answer = done))
    reading.value = false
  })
  const actions = computed(() => [
    { label: 'Cancel' },
    { label: 'Add', loading: reading.value, onClick: add },
  ])
  const { buttons, press } = show((open) =>
    h(
      AdaptiveDialog,
      { open: open.value, title: 'Add your calendar', actions: actions.value },
      { default: () => h('input') },
    ),
  )
  const live = [
    ['Cancel', false],
    ['Add', false],
  ]
  expect(buttons()).toEqual(live)
  press('Add')
  await nextTick()
  expect(buttons()).toEqual([
    ['Cancel', false],
    ['Add', true],
  ])
  press('Add')
  expect(add).toHaveBeenCalledTimes(1)
  answer()
  await vi.waitFor(() => expect(buttons()).toEqual(live))
})

it('shows that a question works too, its own Cancel beside it', async () => {
  const deleting = vi.fn(() => new Promise<void>(() => undefined))
  const { buttons, press } = show((open) =>
    h(AdaptiveDialog, {
      open: open.value,
      title: 'Delete Work?',
      message: 'Its events go too.',
      actions: [{ label: 'Cancel' }, { label: 'Delete', onClick: deleting }],
    }),
  )
  press('Delete')
  await nextTick()
  press('Delete')
  expect(deleting).toHaveBeenCalledTimes(1)
  expect(buttons()).toEqual([
    ['Cancel', false],
    ['Delete', true],
  ])
})

it('closes on an action without a deed', async () => {
  const { open, press } = show((open) =>
    h(AdaptiveDialog, {
      open: open.value,
      'onUpdate:open': (value: boolean) => (open.value = value),
      title: 'Read',
      actions: [{ label: 'Close' }],
    }),
  )
  press('Close')
  await nextTick()
  expect(open.value).toBe(false)
})

it('leaves the buttons to a window that draws its own', () => {
  const { buttons } = show((open) =>
    h(
      AdaptiveDialog,
      { open: open.value, title: 'Own', actions: [{ label: 'Add' }] },
      { actions: () => h('button', 'Mine') },
    ),
  )
  expect(buttons()).toEqual([['Mine', false]])
})
