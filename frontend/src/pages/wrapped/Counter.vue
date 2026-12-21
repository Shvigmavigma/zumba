<script setup>
import { computed, inject, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { motion } from './motion'

const props = defineProps({ value: { type: Number, required: true }, order: { type: Number, default: 0 } })
const { locale } = useI18n()
const format = computed(() => new Intl.NumberFormat(locale.value))
const shown = ref(props.value)
const landed = ref(false)
// A kept slide counts again each time it comes on screen.
const visible = inject('shown', ref(true))

onMounted(() => {
  watch([motion, visible], ([enabled, on], _, cleanup) => {
    if (!on) return
    landed.value = false
    if (!enabled) {
      shown.value = props.value
      return
    }
    const start = performance.now() + 340 + 90 * props.order
    shown.value = 0
    let frame
    function tick(now) {
      const t = Math.min(1, Math.max(0, (now - start) / 1000))
      shown.value = Math.trunc(props.value * (1 - (1 - t) ** 4))
      if (t < 1) frame = requestAnimationFrame(tick)
      else landed.value = true
    }
    frame = requestAnimationFrame(tick)
    cleanup(() => cancelAnimationFrame(frame))
  }, { immediate: true })
})
</script>

<template>
  <span class="counter" :class="{ landed }" :aria-label="format.format(value)" :data-target="value">
    <span class="count-up" aria-hidden="true">{{ format.format(shown) }}</span>
  </span>
</template>

<style scoped>
.counter { display: inline-grid; white-space: nowrap; font-variant-numeric: tabular-nums; }
.counter::before, .count-up { grid-area: 1 / 1; }
.counter::before { content: attr(aria-label); visibility: hidden; }
.landed { animation: impact .18s ease-out; }
@keyframes impact {
  32% { transform: scale(1.13); }
  70% { transform: scale(.98); }
}
</style>
