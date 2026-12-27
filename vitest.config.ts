import path from 'node:path'
import vue from '@vitejs/plugin-vue'
import { lucideIconsPlugin } from 'frappe-ui/vite/lucideIconsPlugin'
import { defineConfig } from 'vitest/config'

//// Neoffice — the tests read frappe-ui's calendar and date picker as the build serves them.
import { neofficeCalendarI18n } from './frontend/neoffice-calendar-i18n'
import { gzippedAsset } from './scripts/vite-gzipped-asset.mjs'

const frontend = path.resolve(__dirname, 'frontend')
const jsdomVmEnvironment = path.resolve(frontend, 'src/test/jsdom-vm-env.mjs')

const UNIFIED_INCLUDES = [
  'src/{api,shell,platform,composition}/**/*.test.{js,ts}',
  'src/apps/drive/{files,client}/**/*.test.{js,ts}',
  'src/apps/{writer,sheets,slides}/surface/**/*.test.{js,ts}',
  'packages/collab-client/src/**/*.test.ts',
]

const UNIFIED_NATIVE_THREADS = [
  'src/composition/routes.test.ts',
  'src/composition/notifications/NotificationsBell.test.ts',
  'src/shell/GuestSurface.test.ts',
  'src/apps/sheets/surface/SheetsSurface.versions.test.ts',
  'src/apps/sheets/surface/recovery.test.ts',
  'src/apps/writer/surface/writer-surface-freeze.test.ts',
  'src/apps/drive/files/pages/FilesPage.test.ts',
  'src/apps/drive/files/features/downloads.test.ts',
]

const LEGACY_NODE_THREADS = [
  'src/apps/sheets/core/**/*.test.{js,ts}',
  'src/apps/sheets/sync/editor/**/*.test.{js,ts}',
  'src/apps/sheets/sync/everyKind.test.ts',
  'src/apps/sheets/sync/fastFile.test.ts',
  'src/apps/sheets/sync/importedCopy.test.ts',
  'src/apps/sheets/sync/nextCopy.test.ts',
  'src/apps/sheets/sync/recordedRuns.test.ts',
  'src/apps/sheets/sync/workbook.test.ts',
  'src/apps/sheets/sync/xlsxDownload.test.ts',
  'src/apps/sheets/collab/agent.test.ts',
  'src/apps/sheets/collab/check.test.ts',
  'src/apps/sheets/collab/encode.test.ts',
  'src/apps/sheets/collab/history.test.ts',
  'src/apps/sheets/collab/index.test.ts',
  'src/apps/sheets/collab/limits.test.ts',
  'src/apps/sheets/collab/persist.test.ts',
  'src/apps/sheets/collab/schema.test.ts',
  'src/apps/sheets/collab/split.test.ts',
  'src/apps/sheets/collab/state.test.ts',
  'src/apps/sheets/collab/types.test.ts',
  'src/apps/writer/collab/bundles.test.ts',
]

const LEGACY_NATIVE_THREADS = [
  'src/apps/sheets/collab/bundles.test.ts',
  'src/apps/sheets/collab/conversion.test.ts',
  'src/apps/sheets/collab/html.test.ts',
  'src/apps/sheets/sync/session/**/*.test.{js,ts}',
  'src/apps/sheets/sync/versionFile.test.ts',
  'src/boot/config.test.ts',
  'src/router/staticRoutes.test.ts',
  'src/apps/mail/router.test.ts',
  'src/apps/mail/stores/session.test.ts',
  'src/apps/slides/index.test.ts',
  'src/apps/slides/collab/deckJson.test.ts',
  'src/apps/sheets/canvas/text-centre.test.ts',
  'src/apps/sheets/components/SheetEditor/useShortcuts.test.ts',
  'src/apps/writer/recovery/deviceCopies.test.ts',
  'src/apps/meet/utils/diagnostics/problemReport.test.ts',
  'src/apps/drive/index.test.ts',
]

export default defineConfig({
  root: frontend,
  //// Neoffice — neofficeCalendarI18n: see its import.
  plugins: [neofficeCalendarI18n(), vue(), lucideIconsPlugin(), gzippedAsset()],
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
      { find: /^frappe-ui$/, replacement: path.resolve(frontend, 'src/test/frappe-ui-stub.ts') },
    ],
  },
  test: {
    environment: jsdomVmEnvironment,
    pool: 'vmForks',
    passWithNoTests: true,
    //// Neoffice — and the global __() of the suite's own boot, as our code under test calls it (#1316).
    setupFiles: [
      path.resolve(frontend, 'src/test/setup.ts'),
      path.resolve(frontend, 'src/test/translation-setup.ts'),
    ],
    server: { deps: { inline: [/@tiptap\/extension-collaboration/] } },
    retry: process.env.CI ? 2 : 0,
    maxWorkers: process.env.CI ? undefined : 4,
    vmMemoryLimit: '1GB',
    silent: true,
    projects: [
      {
        extends: true,
        test: {
          name: 'unified',
          include: UNIFIED_INCLUDES,
          exclude: UNIFIED_NATIVE_THREADS,
        },
      },
      {
        extends: true,
        test: {
          name: 'unified-native',
          pool: 'threads',
          environment: 'jsdom',
          include: UNIFIED_NATIVE_THREADS,
        },
      },
      {
        extends: true,
        test: {
          name: 'legacy',
          include: ['src/**/*.test.{js,ts}'],
          exclude: [
            'src/{api,shell,platform,composition}/**/*.test.{js,ts}',
            'src/apps/drive/{files,client}/**/*.test.{js,ts}',
            'src/apps/{writer,sheets,slides}/surface/**/*.test.{js,ts}',
            ...LEGACY_NATIVE_THREADS,
            ...LEGACY_NODE_THREADS,
          ],
        },
      },
      {
        extends: true,
        test: {
          name: 'legacy-native',
          pool: 'threads',
          environment: 'jsdom',
          include: LEGACY_NATIVE_THREADS,
        },
      },
      {
        extends: true,
        test: {
          name: 'legacy-node',
          pool: 'threads',
          environment: 'node',
          include: LEGACY_NODE_THREADS,
        },
      },
    ],
    coverage: {
      provider: 'v8',
      reportOnFailure: true,
      include: ['src/**/*.{js,ts,vue}'],
      exclude: [
        '**/*.test.{js,ts}',
        '**/test-utils.{js,ts}',
        '**/*.d.ts',
        '**/__fixtures__/**',
        'src/apps/sheets/core/ironcalc-gate/**',
        'src/test/**',
      ],
      reporter: ['text', 'json-summary', 'lcov', 'cobertura'],
      reportsDirectory: 'test-results/coverage',
    },
  },
})
