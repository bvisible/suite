//// Neoffice — added file (no upstream equivalent). What the file page does with each answer of the server about a document's
//// editor (get_craft_editor_config): an editor frames it; a type no editor takes, and a PDF the site has no editor for, are
//// handed back to the page; a site without the editor of a document says so and offers the file, and never sends it anywhere
//// (maintenance#1570: Collabora and the outside viewer are gone).
import { afterEach, describe, expect, it, vi } from 'vitest'
import { createApp, defineComponent, h, nextTick } from 'vue'

import CraftPreview from './CraftPreview.vue'

const { server } = vi.hoisted(() => ({
  // What the next call of `get_craft_editor_config` does, and what each call asked.
  server: { answer: null as unknown, fails: false, asked: [] as Record<string, unknown>[] },
}))

vi.mock('./callMethod', () => ({
  callMethod: async (_method: string, args: Record<string, unknown>) => {
    server.asked.push(args)
    if (server.fails) throw new Error('down')
    return server.answer
  },
}))
vi.mock('./CraftEditor.vue', async () => {
  const { defineComponent, h } = await import('vue')
  return {
    default: defineComponent({
      props: ['config'],
      setup: (props) => () => h('div', { class: 'editor' }, String(props.config.editor)),
    }),
  }
})
vi.mock('frappe-ui', async () => {
  const { defineComponent, h } = await import('vue')
  return {
    Button: defineComponent({
      props: ['href'],
      setup:
        (props, { slots }) =>
        () =>
          h(props.href ? 'a' : 'button', { href: props.href }, slots.default?.()),
    }),
  }
})

const hosts: HTMLElement[] = []

async function mount(props: { node?: string; title?: string; requested?: string } = {}) {
  const handedBack = vi.fn()
  const host = document.createElement('div')
  document.body.appendChild(host)
  hosts.push(host)
  createApp(
    defineComponent({
      render: () =>
        h(CraftPreview, {
          node: props.node ?? 'n1',
          title: props.title ?? 'a.docx',
          requested: props.requested,
          download: '/download/n1',
          onHandsBack: handedBack,
        }),
    }),
  ).mount(host)
  for (let tick = 0; tick < 5; tick++) await nextTick()
  return { host, handedBack }
}

afterEach(() => {
  hosts.splice(0).forEach((host) => host.remove())
  server.answer = null
  server.fails = false
  server.asked = []
})

describe('CraftPreview', () => {
  it('frames the document in the editor the server names, asking for imports too', async () => {
    server.answer = { available: true, editor: 'word' }
    const { host, handedBack } = await mount()
    expect(host.querySelector('.editor')?.textContent).toBe('word')
    expect(server.asked).toEqual([{ file_id: 'n1', imports: 1 }])
    expect(handedBack).not.toHaveBeenCalled()
  })

  it('names the PDF editor for a PDF', async () => {
    server.answer = { available: true, editor: 'pdf' }
    await mount({ title: 'a.pdf', requested: 'pdf' })
    expect(server.asked).toEqual([{ file_id: 'n1', imports: 1, requested: 'pdf' }])
  })

  it('hands a type no editor takes back to the page, and shows nothing of its own', async () => {
    server.answer = { available: false, reason: 'File type not supported' }
    const { host, handedBack } = await mount({ title: 'old.ppt' })
    expect(handedBack).toHaveBeenCalledTimes(1)
    expect(host.querySelector('.editor')).toBeNull()
    expect(host.textContent).not.toContain('unavailable')
  })

  it('says so and offers the file when the site has no build of the editor of a document', async () => {
    server.answer = {
      available: false,
      editor: 'word',
      reason: 'The editor is not installed on this site',
    }
    const { host, handedBack } = await mount()
    expect(handedBack).not.toHaveBeenCalled()
    expect(host.textContent).toContain('The editor is unavailable')
    expect(host.querySelector('a')?.getAttribute('href')).toBe('/download/n1')
  })

  it("hands a PDF back to upstream's viewer when the site has no PDF editor, without a word about it", async () => {
    server.answer = {
      available: false,
      editor: 'pdf',
      reason: 'The editor is not installed on this site',
    }
    const { host, handedBack } = await mount({ title: 'a.pdf', requested: 'pdf' })
    expect(handedBack).toHaveBeenCalledTimes(1)
    expect(host.textContent).not.toContain('unavailable')
  })

  it('says so, and never sends the document anywhere, when the question itself fails', async () => {
    server.fails = true
    const { host, handedBack } = await mount()
    expect(handedBack).not.toHaveBeenCalled()
    expect(host.textContent).toContain('The editor is unavailable')
  })
})
