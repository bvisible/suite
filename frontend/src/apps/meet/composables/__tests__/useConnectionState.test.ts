//// Neoffice — added file (no upstream equivalent): upstream deleted it with its own SFU (de20a16cc0); our calls run on our central SFU. Goes when they move to Flock.
import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it } from 'vitest'

import { useConnectionState } from '../useConnectionState'

describe('useConnectionState', () => {
  beforeEach(() => {
    setActivePinia(createPinia())
  })

  it('resets preview, guest connection details, and page errors', () => {
    const connectionState = useConnectionState()
    connectionState.connectionError = 'failed'
    connectionState.isInPreview = false
    connectionState.guestAuthToken = 'token'

    connectionState.$reset()

    expect(connectionState.connectionError).toBeNull()
    expect(connectionState.isInPreview).toBe(true)
    expect(connectionState.guestAuthToken).toBeNull()
  })
})
