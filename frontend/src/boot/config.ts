//// Neoffice — see `setConfig` below.
import { frappeRequest, setConfig } from 'frappe-ui'
import { ref } from 'vue'

import { translate } from '@/boot/translation'
import { onTransportFailure } from '@/platform/transport'

//// Neoffice — some screens of ours call a method by its name through frappe-ui's `createResource`: sharing a
//// calendar, the agenda's private address, the dates of the ERP, the menu's global search. Upstream dropped this
//// line with its own resources (8292f00f1a); without it the call goes to a path beside the page and answers the
//// app's HTML. Drop it once those calls go through `@/api`.
setConfig('resourceFetcher', frappeRequest)

export const mailServerUnavailable = ref(false)
onTransportFailure((error) => {
  if (error.type !== 'MailServerUnavailableError') return
  error.message = translate(
    'The mail server is temporarily unavailable. Please try again in a few minutes.',
  )
  mailServerUnavailable.value = true
})
