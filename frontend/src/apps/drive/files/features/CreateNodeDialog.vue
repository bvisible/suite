<template>
  <Dialog v-model:open="open" :title="dialogTitle" size="md">
    <form ref="form" class="space-y-4" novalidate @submit.prevent="submit">
      <FormControl
        v-model="title"
        :label="__('Name')"
        required
        :error="titleError"
        autofocus
        @update:model-value="titleError = undefined"
      />
      <FormControl
        v-if="request?.kind === 'link'"
        v-model="url"
        :label="__('URL')"
        type="url"
        :placeholder="__('https://')"
        required
        :error="urlError"
        @update:model-value="urlError = undefined"
      />
      <ErrorMessage v-if="error" :message="error" />
      <div class="flex justify-end gap-2">
        <Button :label="__('Cancel')" @click="open = false" />
        <Button
          type="submit"
          variant="solid"
          theme="gray"
          :label="__('Create')"
          :loading="creating"
        />
      </div>
    </form>
  </Dialog>
</template>

<script setup lang="ts">
import { Button, Dialog, ErrorMessage, FormControl } from 'frappe-ui'
import { computed, nextTick, ref, watch } from 'vue'

import { createNode, type CreateNodeInput } from '@/apps/drive/client/nodes'
import type { DriveNode } from '@/apps/drive/client/types'
//// Neoffice — the window's title, the name it proposes and what it refuses go through the catalog; upstream builds
//// them in English from the kind (« New folder »), neoffice-maintenance#1354.
import { translate as __ } from '@/platform/translation'

export interface CreateRequest {
  parent: string
  kind: 'folder' | 'link'
}

const props = defineProps<{ request: CreateRequest | null }>()
const open = defineModel<boolean>('open', { required: true })
const emit = defineEmits<{ created: [node: DriveNode] }>()

const form = ref<HTMLFormElement | null>(null)
const title = ref('')
const url = ref('')
const titleError = ref<string>()
const urlError = ref<string>()
const error = ref<string>()
const creating = ref(false)

//// Neoffice — whole sentences, one per kind: a language does not build them from « New » and a name.
const isLink = computed(() => props.request?.kind === 'link')
const dialogTitle = computed(() => (isLink.value ? __('New link') : __('New folder')))

watch(
  () => [open.value, props.request] as const,
  ([isOpen]) => {
    if (!isOpen) return
    //// Neoffice — see dialogTitle.
    title.value = isLink.value ? '' : __('Untitled folder')
    url.value = ''
    titleError.value = undefined
    urlError.value = undefined
    error.value = undefined
  },
  { immediate: true },
)

async function submit() {
  try {
    const request = props.request
    if (!request || creating.value) return
    error.value = undefined
    //// Neoffice — see the import.
    titleError.value = title.value.trim() ? undefined : __('Enter a name.')
    urlError.value =
      request.kind !== 'link' || validUrl(url.value)
        ? undefined
        : //// Neoffice — see the import.
          __('Enter a full URL, starting with https://.')
    if (titleError.value || urlError.value) {
      await focusField(titleError.value ? 0 : 1)
      return
    }
    creating.value = true
    const created = await createNode(createInput(request, title.value.trim(), url.value.trim()))

    open.value = false
    emit('created', created)
  } catch (cause) {
    //// Neoffice — see dialogTitle.
    error.value =
      cause instanceof Error
        ? cause.message
        : isLink.value
          ? __('Could not create this link.')
          : __('Could not create this folder.')
    return
  } finally {
    creating.value = false
  }
}

function createInput(request: CreateRequest, title: string, url: string): CreateNodeInput {
  const base = { parent_node: request.parent, title }
  return request.kind === 'link' ? { ...base, kind: 'link', url } : { ...base, kind: 'folder' }
}

function validUrl(value: string): boolean {
  try {
    return ['http:', 'https:'].includes(new URL(value.trim()).protocol)
  } catch {
    return false
  }
}

async function focusField(index: number) {
  await nextTick()
  form.value?.querySelectorAll<HTMLInputElement>('input')[index]?.focus()
}
</script>
