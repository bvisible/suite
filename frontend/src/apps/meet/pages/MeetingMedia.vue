<template>
  <!-- //// Neoffice — our central SFU's call path, which upstream removed (de20a16cc0): manifest, « Meet on our own SFU ». -->
  <div
    v-if="failed"
    class="fixed inset-0 grid place-items-center bg-surface-base"
    data-theme="dark"
  >
    <!-- //// Neoffice — our central SFU's call path, which upstream removed (de20a16cc0): manifest, « Meet on our own SFU ». -->
    <div class="space-y-4 px-6 text-center text-ink-gray-9" role="alert">
      <p>{{ __('Could not load the meeting. Try again.') }}</p>
      <Button :label="__('Try again')" @click="load" />
    </div>
  </div>
  <!-- //// Neoffice — our central SFU's call path, which upstream removed (de20a16cc0): manifest, « Meet on our own SFU ». -->
  <PlatformMeeting
    v-else-if="call"
    :key="call.id"
    :meeting-id="meetingId"
    :route="call.route"
    @reload-route="load"
  />
  <!-- //// Neoffice — our central SFU's call path, which upstream removed (de20a16cc0): manifest, « Meet on our own SFU ». -->
  <Meeting v-else :key="meetingId" />
</template>

<script setup lang="ts">
//// Neoffice — our central SFU's call path, which upstream removed (de20a16cc0): manifest, « Meet on our own SFU ».
import { Button } from 'frappe-ui'
import { computed, onScopeDispose, ref, shallowRef, watch } from 'vue'
import { useRoute } from 'vue-router'

//// Neoffice — our central SFU's call path, which upstream removed (de20a16cc0): manifest, « Meet on our own SFU ».
import { translate as __ } from '@/platform/translation'

import { loadMeetingMediaRoute, type AlternateMediaRoute } from '../media/route'
import Meeting from './Meeting.vue'
//// Neoffice — our central SFU's call path, which upstream removed (de20a16cc0): manifest, « Meet on our own SFU ».
import PlatformMeeting from './PlatformMeeting.vue'

const route = useRoute()
//// Neoffice — our central SFU's call path, which upstream removed (de20a16cc0): manifest, « Meet on our own SFU ».
const meetingId = computed(() => String(route.params.meetingId ?? ''))
const call = shallowRef<{ id: number; route: Promise<AlternateMediaRoute> }>()
const failed = ref(false)
let calls = 0
let controller: AbortController | undefined

function load() {
  controller?.abort()
  const request = (controller = new AbortController())
  //// Neoffice — our central SFU's call path, which upstream removed (de20a16cc0): manifest, « Meet on our own SFU ».
  failed.value = false
  call.value = { id: ++calls, route: new Promise((resolve) => void open(request, resolve)) }
}

//// Neoffice — our central SFU's call path, which upstream removed (de20a16cc0): manifest, « Meet on our own SFU ».
async function open(request: AbortController, show: (route: AlternateMediaRoute) => void) {
  try {
    const result = await loadMeetingMediaRoute(meetingId.value, request.signal)
    if (request.signal.aborted) return
    //// Neoffice — our central SFU's call path, which upstream removed (de20a16cc0): manifest, « Meet on our own SFU ».
    if (result.backend === 'alternate') show(result)
    else call.value = undefined
  } catch {
    //// Neoffice — our central SFU's call path, which upstream removed (de20a16cc0): manifest, « Meet on our own SFU ».
    if (!request.signal.aborted) failed.value = true
  }
}

//// Neoffice — our central SFU's call path, which upstream removed (de20a16cc0): manifest, « Meet on our own SFU ».
if (window.meet_media_routing === true) watch(meetingId, load, { immediate: true })
onScopeDispose(() => controller?.abort())
</script>
