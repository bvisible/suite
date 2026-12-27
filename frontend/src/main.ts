import './index.css'

import { createPinia } from 'pinia'
import { createApp } from 'vue'

import App from '@/App.vue'
import { installEventReminders } from '@/apps/calendar'
import { installMailReminders } from '@/apps/mail'
import { clearSlidesUserData } from '@/apps/slides/utils/serviceWorker'
//// Neoffice — dates in the reader's language (boot/dateLocale.ts, #1316).
import { setDateLocale } from '@/boot/dateLocale'
import { initSentry } from '@/boot/sentry'
import { documentTypes } from '@/composition/documentRegistry'
import { watchBuild } from '@/platform/build'
import { DOCUMENT_TYPES_KEY } from '@/platform/contracts'
import { initializeCursor } from '@/platform/cursor'
import { installErrorLog } from '@/platform/error-log'
import { installApiErrorHandler } from '@/platform/server-state'
import { useSession } from '@/platform/session'
import { initializeTheme } from '@/platform/theme'
import { installUserTimeZone } from '@/platform/time-zone'
import { translationPlugin, ready as translationsReady } from '@/platform/translation'
import router, { preloadAvailableAreas, preloadPage } from '@/router'

//// Neoffice — before anything formats a date: dayjs reads English until told otherwise (#1316).
setDateLocale()
initializeCursor()
installUserTimeZone()
watchBuild()
installEventReminders({ open: (path) => void router.push(path) })
installMailReminders({ open: (path) => void router.push(path) })

const app = createApp(App)
app.use(translationPlugin)
app.provide(DOCUMENT_TYPES_KEY, documentTypes)

useSession().onLogout(clearSlidesUserData)

import('@/shell/ShellLayout.vue').catch(() => {})
void translationsReady.then(() => preloadPage(window.location.pathname))

void initializeTheme()
await Promise.all([
  initSentry(app, router),
  translationsReady,
  import('@/boot/config').catch((error: unknown) => console.error(error)),
  //// Neoffice — our own screens' calls (boot/resourceFetcher.ts).
  import('@/boot/resourceFetcher').catch((error: unknown) => console.error(error)),
])

installErrorLog(app)
installApiErrorHandler(app)

app.use(createPinia())
app.use(router)

router
  .isReady()
  .catch(() => {})
  .then(() => {
    app.mount('#app')
    preloadAvailableAreas()
  })
