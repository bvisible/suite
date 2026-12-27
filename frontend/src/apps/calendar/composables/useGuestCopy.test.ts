//// Neoffice — added file (no upstream equivalent): an event of a calendar kept in Neoffice is nobody's copy.
import { describe, expect, it, vi } from 'vitest'

import { useGuestCopy } from '@/apps/calendar/composables/useGuestCopy'

const store = vi.hoisted(() => ({
  accountId: 'local-anna' as string,
  participantIdentities: { data: [{ email: 'anna@example.com' }] },
}))
vi.mock('@/apps/calendar/stores/user', () => ({ userStore: () => store }))

describe('who organises an event', () => {
  it('leaves the owner of a calendar kept in Neoffice every event of it, whoever wrote it', () => {
    store.accountId = 'local-anna'
    const organisedElsewhere = useGuestCopy()

    expect(organisedElsewhere({ organizer: 'ben@example.com', account: 'local-anna' })).toBe(false)
    expect(organisedElsewhere({ organizer: 'ben@example.com' })).toBe(false)
  })

  it('still tells the copy of an invitation, in the calendar of a mailbox', () => {
    store.accountId = 'c'
    const organisedElsewhere = useGuestCopy()

    expect(organisedElsewhere({ organizer: 'ben@example.com', account: 'c' })).toBe(true)
    expect(organisedElsewhere({ organizer: 'mailto:Anna@example.com', account: 'c' })).toBe(false)
  })
})
