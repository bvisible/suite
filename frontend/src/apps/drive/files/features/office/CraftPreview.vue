<!-- //// Neoffice — added file (no upstream equivalent): the file page opens an Office document or a PDF in one of our Craft
     editors (suite/drive/wopi/craft.py): NeoWrite, NeoSheet, NeoSlides and NeoPDF. They are browser builds served by this
     site, so the document never leaves it (maintenance#1570: Collabora and the outside viewer are gone).
     It asks the server which editor takes the file, and answers in one of four ways, none of which sends a document anywhere:
     - an editor opens it: CraftEditor frames it;
     - the type has no editor (.ppt, .odp…) or the site has no build of the PDF editor: `hands-back`, and the page shows
       what it shows without the editors (download, upstream's PDF viewer, the text of a .csv);
     - the site has no build of the editor: say so and offer the file;
     - still asking: a spinner. //// -->
<template>
  <CraftEditor v-if="config" :config="config" :preview-entity="entity" />
  <div
    v-else-if="state === 'probing'"
    class="flex h-full w-full flex-col items-center justify-center gap-3"
  >
    <LucideLoaderCircle class="size-7 animate-spin text-ink-gray-6" />
  </div>
  <div
    v-else-if="state === 'unavailable'"
    class="m-auto flex h-fit max-w-[450px] flex-col items-center justify-center gap-4 rounded-4 bg-surface-base p-10 text-center text-2xl-medium shadow-xl"
  >
    <LucideAlertCircle class="size-10" />
    <span class="text-ink-gray-8">{{ __('The editor is unavailable') }}</span>
    <span class="text-center text-p-base text-ink-gray-7">
      {{ __('The document editor did not start. Your document has not left this server.') }}
    </span>
    <div class="flex w-full flex-col gap-2">
      <!-- the build may have been installed meanwhile -->
      <Button class="w-full" variant="subtle" @click="probe">{{ __('Try again') }}</Button>
      <Button class="w-full" variant="solid" :href="download">{{ __('Download') }}</Button>
    </div>
  </div>
</template>

<script setup lang="ts">
import LucideAlertCircle from '~icons/lucide/alert-circle'
import LucideLoaderCircle from '~icons/lucide/loader-circle'
import { Button } from 'frappe-ui'
import { computed, onMounted, ref, watch } from 'vue'

import { translate as __ } from '@/platform/translation'

import { callMethod } from './callMethod'
import CraftEditor from './CraftEditor.vue'

const props = defineProps<{
  // The Drive node of the file, and its title (the server reads the title again).
  node: string
  title: string
  // `pdf`: the PDF editor, which the server does not take by default; empty: the one of the type.
  requested?: string
  // The URL that downloads the file as it is.
  download: string
}>()
const emit = defineEmits<{ 'hands-back': [] }>()

// What the server said about this document's editor (get_craft_editor_config): `probing` while asking; `editor` when one
// opens it (`config` holds its session); `unavailable` when this site has no build of it or the answer did not come;
// `viewer` when no editor takes the type, which the page then shows its own way.
type State = 'probing' | 'editor' | 'unavailable' | 'viewer'
interface EditorAnswer {
  available?: boolean
  editor?: string
}
const config = ref<(EditorAnswer & Record<string, unknown>) | null>(null)
const state = ref<State>('probing')
const entity = computed(() => ({ name: props.node, file_name: props.title }))

async function probe() {
  const asked = props.node
  state.value = 'probing'
  config.value = null
  try {
    // `imports`: this page also opens a type an editor imports (.xls, .csv, .doc…), which CraftEditor saves as a new file of
    // the editor's type next to it.
    const answer = await callMethod<EditorAnswer & Record<string, unknown>>(
      'suite.drive.wopi.craft.get_craft_editor_config',
      { file_id: asked, imports: 1, ...(props.requested ? { requested: props.requested } : {}) },
    )
    if (asked !== props.node) return
    if (answer?.available) {
      config.value = answer
      state.value = 'editor'
    } else if (answer?.editor && !props.requested) {
      state.value = 'unavailable'
    } else {
      // No editor opens this type, or the PDF editor is not installed: the page's own preview.
      state.value = 'viewer'
      emit('hands-back')
    }
  } catch {
    if (asked !== props.node) return
    // The question itself failed: a PDF goes on to the viewer, a document of another type says so and offers the file.
    if (props.requested) {
      state.value = 'viewer'
      emit('hands-back')
    } else state.value = 'unavailable'
  }
}

onMounted(probe)
// The next file of the folder (the arrows of the page) is another document: ask again.
watch(() => props.node, probe)
</script>
