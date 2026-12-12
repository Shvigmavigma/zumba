<script setup>
// Flowing racing lines (after Kokonut UI's "Background Paths"): a bundle of
// curves is drawn in, then light pulses travel along them. Drawn with the Web
// Animations API on stroke dashes (each path has pathLength="1").
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { prefersReducedMotion } from '../motion/env'
import { racingPaths } from './racingPaths'

const props = defineProps({
  count: { type: Number, default: 14 },
  /** Mirror the bundle horizontally. */
  flip: { type: Boolean, default: false }
})

const svg = ref(null)
const paths = racingPaths(props.count)
let animations = []

onMounted(() => {
  if (prefersReducedMotion() || !svg.value || typeof svg.value.animate !== 'function') return
  // The visible stretch of a line is its first dash: [0, 0] → [0, 1] draws it in.
  svg.value.querySelectorAll('.lines__base').forEach((line, index) => {
    animations.push(line.animate([
      { strokeDasharray: '0 2' },
      { strokeDasharray: '1 2' }
    ], { duration: 1800, delay: index * 60, easing: 'cubic-bezier(0.76, 0, 0.24, 1)', fill: 'backwards' }))
  })
  // A pulse is a short dash that travels from [0, 0.04] to [0.96, 1], forever.
  svg.value.querySelectorAll('.lines__pulse').forEach((pulse, index) => {
    animations.push(pulse.animate([
      { strokeDasharray: '0.04 2', strokeDashoffset: '0' },
      { strokeDasharray: '0.04 2', strokeDashoffset: '-0.96' }
    ], {
      duration: 5200 + Math.round(Math.random() * 3800),
      delay: 1400 + index * 260,
      iterations: Infinity,
      easing: 'cubic-bezier(0.37, 0, 0.63, 1)',
      fill: 'both'
    }))
  })
})

onBeforeUnmount(() => {
  animations.forEach((animation) => animation.cancel())
  animations = []
})
</script>

<template>
  <svg ref="svg" class="lines" :class="{ 'lines--flip': flip }" viewBox="0 0 1200 520" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
    <defs>
      <linearGradient id="lines-pulse" x1="0" y1="0" x2="1" y2="0">
        <stop offset="0" stop-color="var(--bm-cyan)" stop-opacity="0" />
        <stop offset="0.5" stop-color="var(--bm-cyan)" />
        <stop offset="1" stop-color="var(--bm-blue-bright)" />
      </linearGradient>
    </defs>
    <path v-for="(path, index) in paths" :key="`b${index}`" class="lines__base" pathLength="1" :d="path.d" :stroke-width="path.width" :stroke-opacity="path.opacity" />
    <path v-for="(path, index) in paths.filter((_, i) => i % 3 === 1)" :key="`p${index}`" class="lines__pulse" pathLength="1" :d="path.d" stroke="url(#lines-pulse)" />
  </svg>
</template>

<style scoped>
.lines {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  pointer-events: none;
}

.lines--flip {
  transform: scaleX(-1);
}

.lines__base {
  fill: none;
  stroke: var(--c-accent-text);
}

.lines__pulse {
  fill: none;
  stroke-linecap: round;
  stroke-width: 1.6;
  opacity: 0.75;
  filter: drop-shadow(0 0 6px var(--bm-cyan));
}

:root[data-theme='light'] .lines__pulse {
  opacity: 0.55;
}

@media (prefers-reduced-motion: reduce) {
  .lines__pulse {
    display: none;
  }
}
</style>
