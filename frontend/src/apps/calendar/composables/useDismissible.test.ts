//// Neoffice — added file (no upstream equivalent): see useDismissible.ts.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ref } from 'vue'

import { useDismissible } from './useDismissible'

describe('a click beside the window of an event', () => {
  beforeEach(() => vi.useFakeTimers())
  afterEach(() => vi.useRealTimers())

  it('closes it', () => {
    const dismissible = useDismissible(ref(true))

    vi.advanceTimersByTime(800)

    expect(dismissible.value).toBe(true)
  })

  it('does not while it may be the second half of the double click that opened it', () => {
    const show = ref(false)
    const dismissible = useDismissible(show)

    vi.advanceTimersByTime(60_000)
    show.value = true
    vi.advanceTimersByTime(450)

    expect(dismissible.value).toBe(false)
  })

  it('counts from the last time the window was opened', () => {
    const show = ref(true)
    const dismissible = useDismissible(show)

    vi.advanceTimersByTime(5000)
    show.value = false
    show.value = true
    vi.advanceTimersByTime(450)
    expect(dismissible.value).toBe(false)

    vi.advanceTimersByTime(50)
    expect(dismissible.value).toBe(true)
  })
})
