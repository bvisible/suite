//// Neoffice — added file (no upstream equivalent): our screens that call a method by its name through frappe-ui's
//// `createResource` must reach /api/method. Their own tests stand in for `createResource`, so only this one sees it.
import { expect, it, vi } from 'vitest'

const frappeUi = vi.hoisted(() => ({ setConfig: vi.fn(), frappeRequest: vi.fn() }))
vi.mock('frappe-ui', () => frappeUi)

it('has a method called by its name sent to the server', async () => {
  await import('./resourceFetcher')

  expect(frappeUi.setConfig).toHaveBeenCalledWith('resourceFetcher', frappeUi.frappeRequest)
})
