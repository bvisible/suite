<template>
  <EmojiPicker side="top" align="end" @select="selectReaction">
    <Button
      variant="ghost"
      :size
      icon="lucide-smile-plus"
      :label="__('Add reaction')"
      :tooltip="__('Add reaction')"
    />
  </EmojiPicker>
</template>

<script setup lang="ts">
import { Button } from 'frappe-ui'

import EmojiPicker from '@/platform/emoji-picker/EmojiPicker.vue'
import { translate as __ } from '@/platform/translation'

//// Neoffice — our central SFU's call path, which upstream removed (de20a16cc0): manifest, « Meet on our own SFU ».
import { isChatReaction } from '../../../../../suite/meet/types/chatReactions'

const { size = 'xs' } = defineProps<{ size?: 'xs' | 'md' }>()
const emit = defineEmits<{ select: [emoji: string] }>()

function selectReaction(emoji: string) {
  if (isChatReaction(emoji)) emit('select', emoji)
}
</script>
