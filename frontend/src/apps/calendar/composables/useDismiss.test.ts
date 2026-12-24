//// Neoffice — added file (no upstream equivalent): see useDismiss.ts.
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { ref } from 'vue'

import { useDismiss } from './useDismiss'

describe('a click beside the window of an event', () => {
  beforeEach(() => vi.useFakeTimers())
  afterEach(() => vi.useRealTimers())

  it('leaves it', () => {
    const leave = vi.fn()
    const dismiss = useDismiss(ref(true), leave)

    vi.advanceTimersByTime(800)
    dismiss()

    expect(leave).toHaveBeenCalledOnce()
  })

  it('does not when it is the second half of the double click that opened it', () => {
    const show = ref(false)
    const leave = vi.fn()
    const dismiss = useDismiss(show, leave)

    vi.advanceTimersByTime(60_000)
    show.value = true
    vi.advanceTimersByTime(450)
    dismiss()

    expect(leave).not.toHaveBeenCalled()
  })

  it('counts from the last time the window was opened', () => {
    const show = ref(true)
    const leave = vi.fn()
    const dismiss = useDismiss(show, leave)

    vi.advanceTimersByTime(5000)
    show.value = false
    show.value = true
    dismiss()

    expect(leave).not.toHaveBeenCalled()
  })
})
