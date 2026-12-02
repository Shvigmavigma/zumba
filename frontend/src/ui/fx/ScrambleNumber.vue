<script setup>
// A reading that searches for its digits before it settles, like a timing
// screen finding its numbers: every digit runs through random ones and they
// lock in from left to right. It plays when the reading first appears (and
// when a value arrives after a placeholder such as "—"); later changes just
// swap, so a live value does not flicker on every update.
import { onBeforeUnmount, onMounted, ref, watch } from 'vue'

const props = defineProps({
  value: { type: [String, Number], default: '' },
  duration: { type: Number, default: 1000 },
  delay: { type: Number, default: 0 }
})

// How often a running digit changes: fast enough to read as searching, slow
// enough not to strobe.
const STEP_MS = 55

const shown = ref(String(props.value))
let frame = 0

function reducedMotion() {
  return typeof window !== 'undefined' && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
}

function stop() {
  if (frame) cancelAnimationFrame(frame)
  frame = 0
}

function play(target) {
  stop()
  const text = String(target)
  const digits = [...text].flatMap((char, index) => (/\d/.test(char) ? [index] : []))
  if (!digits.length || reducedMotion()) {
    shown.value = text
    return
  }
  // Each digit locks in at its own moment, the first one about a third in.
  const lockAt = new Map(digits.map((index, order) => [index, 0.35 + 0.65 * (order + 1) / digits.length]))
  const start = performance.now() + props.delay
  let lastStep = -1
  const tick = now => {
    const progress = Math.min(1, Math.max(0, (now - start) / props.duration))
    const step = Math.floor((now - start) / STEP_MS)
    if (step !== lastStep || progress === 1) {
      lastStep = step
      shown.value = [...text].map((char, index) => (lockAt.has(index) && progress < lockAt.get(index) ? String(Math.floor(Math.random() * 10)) : char)).join('')
    }
    frame = progress < 1 ? requestAnimationFrame(tick) : 0
  }
  frame = requestAnimationFrame(tick)
}

onMounted(() => play(props.value))

watch(() => props.value, (next, previous) => {
  if (/\d/.test(String(previous ?? ''))) {
    stop()
    shown.value = String(next)
  } else {
    play(next)
  }
})

onBeforeUnmount(stop)
</script>

<template>
  <span class="scramble" :aria-label="String(value)"><span aria-hidden="true">{{ shown }}</span></span>
</template>

<style scoped>
.scramble {
  font-variant-numeric: tabular-nums;
}
</style>
