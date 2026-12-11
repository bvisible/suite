<!-- //// Neoffice — added file (no upstream equivalent): a blank Office file (.docx, .xlsx, .pptx) of the Drive, which opens
     in its Craft editor at once (suite/drive/wopi/editor.py, create_office_file; the entries of the « New » menu are in
     officeFiles.ts). //// -->
<template>
  <Dialog v-model:open="open" :title="heading" size="md">
    <form class="space-y-4" novalidate @submit.prevent="submit">
      <FormControl
        v-model="fileName"
        autofocus
        :label="__('Name')"
        @update:model-value="error = ''"
      />
      <ErrorMessage v-if="error" :message="error" />
      <div class="flex justify-end gap-2">
        <Button :label="__('Cancel')" @click="open = false" />
        <Button
          type="submit"
          variant="solid"
          theme="gray"
          :label="__('Create')"
          :disabled="!fileName.trim()"
          :loading="creating"
        />
      </div>
    </form>
  </Dialog>
</template>

<script setup lang="ts">
import { Button, Dialog, ErrorMessage, FormControl } from 'frappe-ui'
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'

import { driveNodeRoute } from '@/apps/drive'
import { translate as __ } from '@/platform/translation'

import { callMethod } from './callMethod'
import { OFFICE_FILES, type OfficeKind } from './officeFiles'

const props = defineProps<{ parent: string | null; fileType: OfficeKind | null }>()
const open = defineModel<boolean>('open', { required: true })
const emit = defineEmits<{ created: [file: { file_id: string; file_name: string }] }>()

const router = useRouter()
const fileName = ref('')
const error = ref('')
const creating = ref(false)
const heading = computed(
  () =>
    OFFICE_FILES.find((file) => file.kind === props.fileType)?.heading() ?? __('Create a Document'),
)

// Every opening starts with an empty name.
watch(open, (shown) => {
  if (!shown) return
  fileName.value = ''
  error.value = ''
})

async function submit() {
  const title = fileName.value.trim()
  if (!title || !props.fileType || creating.value) return
  creating.value = true
  try {
    const file = await callMethod<{ file_id: string; file_name: string }>(
      'suite.drive.wopi.editor.create_office_file',
      { file_type: props.fileType, title, parent: props.parent },
    )
    open.value = false
    emit('created', file)
    // The new file opens in its editor right away.
    await router.push(driveNodeRoute(file.file_id, file.file_name, 'file'))
  } catch (failure) {
    error.value =
      failure instanceof Error && failure.message
        ? failure.message
        : __('The file could not be created.')
  } finally {
    creating.value = false
  }
}
</script>
