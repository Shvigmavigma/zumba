<script setup>
// Number that counts up when it first scrolls into view and eases between
// later values (React Bits' CountUp, on requestAnimationFrame).
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { onceInView, prefersReducedMotion } from '../motion/env'

const props = defineProps({
  value: { type: [Number, String], default: 0 },
  duration: { type: Number, default: 1600 },
  decimals: { type: Number, default: 0 },
  /** Group thousands with a thin space, like a timing screen. */
  group: { type: Boolean, default: true },
  prefix: { type: String, default: '' },
  suffix: { type: String, default: '' }
})

const root = ref(null)
const shown = ref(0)
const started = ref(false)
let animation = null
let stopObserving = null

const target = computed(() => {
  const number = Number(props.value)
  return Number.isFinite(number) ? number : 0
})

const isNumeric = computed(() => Number.isFinite(Number(props.value)))

const text = computed(() => {
  const fixed = shown.value.toFixed(props.decimals)
  if (!props.group) return fixed
  const [whole, fraction] = fixed.split('.')
  const grouped = whole.replace(/\B(?=(\d{3})+(?!\d))/g, ' ')
  return fraction ? `${grouped},${fraction}` : grouped
})

// anime.js "outExpo", the curve this counter used before.
const outExpo = (t) => (t >= 1 ? 1 : 1 - (2 ** (-10 * t)))

function stopAnimation() {
  if (animation) window.cancelAnimationFrame(animation)
  animation = null
}

function run(from, to) {
  stopAnimation()
  if (prefersReducedMotion()) {
    shown.value = to
    return
  }
  const startedAt = performance.now()
  const step = (now) => {
    const progress = Math.min(1, (now - startedAt) / props.duration)
    shown.value = from + ((to - from) * outExpo(progress))
    animation = progress < 1 ? window.requestAnimationFrame(step) : null
  }
  animation = window.requestAnimationFrame(step)
}

onMounted(() => {
  stopObserving = onceInView(root.value, () => {
    started.value = true
    run(0, target.value)
  })
})

watch(target, (to, from) => {
  if (started.value) run(Number.isFinite(from) ? shown.value : 0, to)
})

onBeforeUnmount(() => {
  stopAnimation()
  stopObserving?.()
})
</script>

<template>
  <span ref="root" class="count-up ui-num">
    <template v-if="isNumeric">{{ prefix }}{{ text }}{{ suffix }}</template>
    <template v-else>{{ value }}</template>
  </span>
</template>
