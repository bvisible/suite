import fs from 'node:fs'
import path from 'node:path'
import ts from 'typescript'

const protocols = new Set([
  'boot/start.ts',
  'platform/session/index.ts',
  'platform/translation/index.ts',
  'platform/pwa/frappe-push-notification.ts',
  'platform/error-log/index.ts',
  'platform/collab/index.ts',
  'apps/sheets/core/load-engine.ts',
  'apps/sheets/sync/session/page.ts',
  'apps/drive/client/links.ts',
  'apps/drive/client/uploads.ts',
  'apps/drive/client/session.ts',
  'apps/drive/files/features/preview/textContent.ts',
  'apps/mail/utils/frameImages.ts',
  'apps/writer/surface/exports.ts',
  'apps/writer/utils/docxexporter.js',
  'apps/slides/service-worker.js',
  'apps/slides/stores/element.js',
  'apps/slides/utils/offlineRequests.js',
  'apps/slides/utils/bundledFonts.ts',
])
//// Neoffice — the files of ours that call a method of the app, or the desk, directly: the Craft editors (Drive), the dates of
//// the ERP, sharing a calendar and the mailbox guard (Calendar), the Séance notes (Meet), the cockpit bridge. The contract layer has no route
//// for them yet; a route is the way out, one owner at a time, and this list the map of what is left.
const forkDirectCalls = new Set([
  'apps/calendar/components/Modals/ShareCalendarModal.vue',
  'apps/calendar/components/Settings/PrivateAddress.vue',
  'apps/calendar/composables/useNeofficeDates.ts',
  'apps/calendar/composables/useOutsideCalendars.ts', //// Neoffice — Google, Outlook and Apple.
  'apps/calendar/router.ts',
  //// Neoffice — the boot, which wires where those calls go.
  'boot/resourceFetcher.ts',
  'apps/drive/files/features/office/CraftEditor.vue',
  'apps/drive/files/features/office/callMethod.ts',
  'apps/drive/files/features/office/craftNora.js',
  'apps/meet/composables/useSeance.ts',
  'shell/NeoCockpitBridge.vue',
  'shell/GlobalSearchDialog.vue',
])
const resources = new Set([
  'createResource',
  'createDocumentResource',
  'createListResource',
  'frappeRequest',
  'call',
  'useCall',
  'useDoc',
])
const builders = new Set(['query', 'mutation', 'infinite', 'upload', 'driveOperation'])

export function checkApiClient(sourceRoot) {
  const failures = []
  for (const file of files(sourceRoot)) {
    const relative = path.relative(sourceRoot, file).split(path.sep).join('/')
    //// Neoffice — the files that call the server directly (`forkDirectCalls` above).
    if (forkDirectCalls.has(relative)) continue
    if (
      /\.(test|spec)\.[jt]s$/.test(relative) ||
      relative.includes('/__fixtures__/') ||
      relative.endsWith('/testClient.ts')
    )
      continue
    const content = fs.readFileSync(file, 'utf8')
    const scripts = file.endsWith('.vue')
      ? [...content.matchAll(/<script\b[^>]*>([\s\S]*?)<\/script>/g)].map((match) => match[1])
      : [content]
    for (const script of scripts) {
      const source = ts.createSourceFile(
        file,
        script,
        ts.ScriptTarget.Latest,
        true,
        ts.ScriptKind.TS,
      )
      const internal =
        relative.startsWith('platform/server-state/') || relative.startsWith('platform/transport/')
      const report = (node) =>
        failures.push(
          `${relative}:${source.getLineAndCharacterOfPosition(node.getStart(source)).line + 1}`,
        )
      function visit(node) {
        if (ts.isImportDeclaration(node) && ts.isStringLiteral(node.moduleSpecifier)) {
          const from = node.moduleSpecifier.text
          const clause = node.importClause
          if (
            clause &&
            !clause.isTypeOnly &&
            clause.namedBindings &&
            ts.isNamedImports(clause.namedBindings)
          ) {
            for (const item of clause.namedBindings.elements) {
              if (item.isTypeOnly) continue
              const name = (item.propertyName ?? item.name).text
              if (
                (from === 'frappe-ui' && resources.has(name)) ||
                (from.includes('server-state') && builders.has(name))
              )
                report(item)
              if (
                from === '@/platform/transport' &&
                ['transport', 'createTransport'].includes(name) &&
                !internal &&
                !protocols.has(relative)
              )
                report(item)
            }
          }
        }
        if (ts.isCallExpression(node) && !internal && !protocols.has(relative)) {
          const call = node.expression.getText(source)
          if (
            ['fetch', 'globalThis.fetch', 'window.fetch', 'frappe.call', 'frappe.request'].includes(
              call,
            )
          )
            report(node)
        }
        ts.forEachChild(node, visit)
      }
      visit(source)
    }
  }
  if (failures.length) throw new Error(`Ordinary calls must use @/api:\n${failures.join('\n')}`)
  console.log(
    'API client boundary passed (no ordinary resource factories, descriptor builders, or direct transport).',
  )
}
function* files(directory) {
  for (const entry of fs.readdirSync(directory, { withFileTypes: true })) {
    const file = path.join(directory, entry.name)
    if (entry.isDirectory()) yield* files(file)
    else if (/\.(vue|[cm]?[jt]sx?)$/.test(entry.name)) yield file
  }
}
