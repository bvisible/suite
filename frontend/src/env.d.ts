/// <reference types="vite/client" />

declare module '*.vue' {
  import type { DefineComponent } from 'vue'
  const component: DefineComponent<Record<string, unknown>, Record<string, unknown>, unknown>
  export default component
}

declare global {
  interface Window {
    csrf_token?: string
    site_name?: string
    //// Neoffice — upstream dropped it with its own SFU; www/suite.py still says it.
    meet_media_routing?: boolean
    meet_summary_available?: boolean
    socketio_port?: string | number
    sentry_dsn?: string
    sentry_environment?: string
    sentry_release?: string
    suite_is_onboarded?: boolean
    suite_can_onboard?: boolean
    suite_workspace_name?: string
    suite_workspace_logo?: string
    suite_allow_public_links?: boolean
    disable_slides_service_worker?: boolean
    max_file_size?: number
    first_day_of_the_week?: string
    translatedMessages?: Record<string, string>
    //// Neoffice — the global translate helper installed by the suite translation plugin.
    //// Neoffice — and its context, as frappe's __() takes it (boot/translation.ts, maintenance#1387).
    __?: (
      message: string,
      replace?: Array<string | number> | null,
      context?: string | null,
    ) => string
  }

  //// Neoffice — bare `__('text')`, available in templates through globalProperties.
  //// Neoffice — and its context, as frappe's __() takes it (boot/translation.ts, maintenance#1387).
  const __: (
    message: string,
    replace?: Array<string | number> | null,
    context?: string | null,
  ) => string

  const __SITE_NAME__: string

  const __SOCKETIO_PORT__: string | number

  const __SUITE_BUILD__: string

  const __CHECKER_YJS__: string

  const __CONVERTER_VERSION__: string
}

export {}
