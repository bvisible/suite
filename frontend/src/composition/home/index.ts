import HomeIcon from '@/composition/home/AreaIcon.vue'
import type { AreaDefinition } from '@/platform/contracts'
import { translate as __ } from '@/platform/translation'

export const homeArea: AreaDefinition = {
  id: 'home',
  label: () => __('Home'),
  icon: HomeIcon,
  //// Neoffice — Suite's home is /suite/home (see router/index.ts): /home is the reader's own home, the desk.
  to: '/suite/home',
  skeleton: { pane: 'page' },
  loadRoutes: () => import('@/composition/home/routes'),
}
