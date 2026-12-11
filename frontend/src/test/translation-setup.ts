//// Neoffice — added file (no upstream equivalent). The suite's code calls the global `__()`, installed at boot by
//// @/boot/translation; a test runs no boot, so a composable that translates a message threw `__ is not defined`
//// (#1316). A component mounted on a bare createApp still needs `app.use(translationPlugin)` for its template.
//// Neoffice — the translator alone, never @/boot/translation: that module asks the site for its catalogue as soon as it is
//// imported, and the request would reach a test that mocks (or has no) transport.
import { translate } from '@/platform/translation/translate'

Object.assign(globalThis, { __: translate })
