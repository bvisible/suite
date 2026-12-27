//// Neoffice — added file (no upstream equivalent): the shell's search field and the answering bar (20.12.2026).
import { afterEach, describe, expect, it, vi } from 'vitest'

import { openSearchBarFirst } from './searchBar'

const cockpit = (openSearchBar?: () => Promise<boolean>) => {
  ;(window as unknown as { NeoCockpit?: unknown }).NeoCockpit = openSearchBar
    ? { openSearchBar }
    : {}
}
const settle = () => new Promise((resolve) => setTimeout(resolve, 0))

describe('openSearchBarFirst', () => {
  afterEach(() => {
    delete (window as unknown as { NeoCockpit?: unknown }).NeoCockpit
  })

  it("opens the bar and leaves the area's own search shut", async () => {
    const open = vi.fn().mockResolvedValue(true)
    const fallback = vi.fn()
    cockpit(open)
    openSearchBarFirst(fallback)
    await settle()
    expect(open).toHaveBeenCalledTimes(1)
    expect(fallback).not.toHaveBeenCalled()
  })

  it("opens the area's own search when nora gives no bar", async () => {
    const fallback = vi.fn()
    cockpit(vi.fn().mockResolvedValue(false))
    openSearchBarFirst(fallback)
    await settle()
    expect(fallback).toHaveBeenCalledTimes(1)
  })

  it("opens the area's own search when the bar fails, or the bundle is older", async () => {
    const fallback = vi.fn()
    cockpit(vi.fn().mockRejectedValue(new Error('boom')))
    openSearchBarFirst(fallback)
    await settle()
    expect(fallback).toHaveBeenCalledTimes(1)
    cockpit()
    openSearchBarFirst(fallback)
    expect(fallback).toHaveBeenCalledTimes(2)
  })
})
