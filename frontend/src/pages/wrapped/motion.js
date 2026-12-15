import { computed } from 'vue'
import { reducedMotion } from '../../ui/motion/env'

// Keep the complete final frame on constrained devices, including in-app browsers.
const light = navigator.connection?.saveData ||
  (navigator.deviceMemory && navigator.deviceMemory <= 2) ||
  (navigator.hardwareConcurrency && navigator.hardwareConcurrency <= 2)

export const motion = computed(() => !reducedMotion.value && !light)
