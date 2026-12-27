//// Neoffice — added file (no upstream equivalent): some screens of ours call a method by its name through frappe-ui's
//// `createResource`: sharing a calendar, the agenda's private address, the dates of the ERP, the menu's global search.
//// Upstream dropped this line with its own resources (8292f00f1a); without it the call goes to a path beside the page
//// and answers the app's HTML. Drop it once those calls go through `@/api`.
import { frappeRequest, setConfig } from 'frappe-ui'

setConfig('resourceFetcher', frappeRequest)
