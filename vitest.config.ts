import path from 'node:path'
import vue from '@vitejs/plugin-vue'
import { lucideIconsPlugin } from 'frappe-ui/vite/lucideIconsPlugin'
import { defineConfig } from 'vitest/config'

//// Neoffice — the tests read frappe-ui's calendar and date picker as the build serves them.
import { neofficeCalendarI18n } from './frontend/neoffice-calendar-i18n'

const frontend = path.resolve(__dirname, 'frontend')

export default defineConfig({
  root: frontend,
  //// Neoffice — neofficeCalendarI18n: see its import.
  plugins: [neofficeCalendarI18n(), vue(), lucideIconsPlugin()],
  resolve: {
    alias: [
      { find: '@', replacement: path.resolve(frontend, 'src') },
      //// Neoffice — the icons of the Craft editors' frame and of the file page's cards (CraftEditor.vue, CraftPreview.vue)
      //// are stubbed: a test reads their place, not their drawing.
      {
        find: /^~icons\/lucide\/(loader-circle|alert-circle|info)$/,
        replacement: path.resolve(frontend, 'src/test/icon-stub.ts'),
      },
      {
        find: 'frappe-ui/experimental',
        replacement: path.resolve(frontend, 'src/test/frappe-ui-experimental-stub.ts'),
      },
      { find: /^frappe-ui$/, replacement: path.resolve(frontend, 'recorder/frappeUi.ts') },
    ],
  },
  test: {
    environment: 'jsdom',
    passWithNoTests: true,
    //// Neoffice — and the global __() of the suite's own boot, as our code under test calls it (#1316).
    setupFiles: [
      path.resolve(frontend, 'src/test/setup.ts'),
      path.resolve(frontend, 'src/test/translation-setup.ts'),
    ],
    server: { deps: { inline: [/@tiptap\/extension-collaboration/] } },
    retry: process.env.CI ? 2 : 0,
    silent: true,
    projects: [
      {
        extends: true,
        test: {
          name: 'unified',
          include: [
            'src/{api,shell,platform,composition}/**/*.test.{js,ts}',
            'src/apps/drive/{files,client}/**/*.test.{js,ts}',
            'src/apps/{writer,sheets,slides}/surface/**/*.test.{js,ts}',
            'packages/collab-client/src/**/*.test.ts',
          ],
        },
      },
      {
        extends: true,
        test: {
          name: 'legacy',
          include: ['src/**/*.test.{js,ts}', 'recorder/**/*.test.{js,ts}'],
          exclude: [
            'src/{api,shell,platform,composition}/**/*.test.{js,ts}',
            'src/apps/drive/{files,client}/**/*.test.{js,ts}',
            'src/apps/{writer,sheets,slides}/surface/**/*.test.{js,ts}',
          ],
        },
      },
    ],
    coverage: {
      provider: 'v8',
      reportOnFailure: true,
      include: ['src/**/*.{js,ts,vue}', 'recorder/**/*.{ts,vue}'],
      exclude: [
        '**/*.test.{js,ts}',
        '**/test-utils.{js,ts}',
        '**/*.d.ts',
        '**/__fixtures__/**',
        'recorder/frappeUi.ts',
        'src/apps/sheets/core/ironcalc-gate/**',
        'src/test/**',
      ],
      reporter: ['text', 'json-summary', 'lcov', 'cobertura'],
      reportsDirectory: 'test-results/coverage',
    },
  },
})
