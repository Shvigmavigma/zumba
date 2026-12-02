<script setup>
// Winter on the floating header: drifts of snow on its top edge and
// clusters of icicles hanging from its bottom edge, as on an eave. It lives
// inside the header bar (which sticks to the top of the screen) and takes
// the bar's width and corners; still, but for a bead of light that now and
// then runs down a long icicle and drops off its tip.
import { computed, onBeforeUnmount, onMounted, ref, useId } from 'vue'
import SnowDrifts from './SnowDrifts.vue'
import { iciclePath, icicles } from './snowShapes'

const root = ref(null)
const width = ref(0)
const radius = ref(22)
const id = useId()
let observer = null

const fringe = computed(() => (width.value ? icicles(width.value, { seed: 11, radius: radius.value, maxLength: 15 }) : []))
const beads = computed(() => [...fringe.value].sort((a, b) => b.h - a.h).slice(0, 3))

onMounted(() => {
  const bar = root.value?.parentElement
  if (!bar) return
  const read = () => {
    width.value = bar.offsetWidth
    radius.value = parseFloat(getComputedStyle(bar).borderTopLeftRadius) || 22
  }
  observer = new ResizeObserver(read)
  observer.observe(bar)
  read()
})

onBeforeUnmount(() => observer?.disconnect())
</script>

<template>
  <span ref="root" class="frost" aria-hidden="true">
    <span v-if="width" class="frost__snow">
      <SnowDrifts :width="width" :left="radius" :right="radius" :seed="20261" :depth="7.5" :coverage="0.58" />
    </span>
    <svg v-if="width" class="frost__ice" :width="width" height="20" :viewBox="`0 0 ${width} 20`" focusable="false">
      <defs>
        <linearGradient :id="`${id}-ice`" x1="0" y1="0" x2="1" y2="0">
          <stop offset="0" stop-color="#f4fbff" stop-opacity="0.95" />
          <stop offset="0.45" stop-color="#cfe8ff" stop-opacity="0.72" />
          <stop offset="1" stop-color="#9ccaf5" stop-opacity="0.55" />
        </linearGradient>
        <linearGradient :id="`${id}-fade`" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stop-color="#fff" stop-opacity="1" />
          <stop offset="0.7" stop-color="#fff" stop-opacity="0.85" />
          <stop offset="1" stop-color="#fff" stop-opacity="0.35" />
        </linearGradient>
        <mask :id="`${id}-mask`" maskContentUnits="userSpaceOnUse">
          <rect x="0" y="0" :width="width" height="20" :fill="`url(#${id}-fade)`" />
        </mask>
      </defs>
      <g :mask="`url(#${id}-mask)`">
        <path v-for="(item, index) in fringe" :key="index" class="frost__icicle" :d="iciclePath(item)" :fill="`url(#${id}-ice)`" />
        <path v-for="(item, index) in fringe" :key="`h${index}`" class="frost__shine" :d="`M ${item.x - item.w * 0.22} 1 L ${item.x - item.w * 0.08} ${item.h * 0.62}`" />
      </g>
      <circle v-for="(item, index) in beads" :key="`b${index}`" class="frost__bead" :cx="item.x" :cy="0" r="1.3" :style="{ '--fall': item.h + 'px', animationDelay: `${index * 3.7 + 2}s` }" />
    </svg>
  </span>
</template>

<style scoped>
.frost {
  position: absolute;
  inset: 0;
  pointer-events: none;
}

.frost__snow {
  position: absolute;
  top: 0;
  left: 0;
}

.frost__ice {
  position: absolute;
  top: 100%;
  left: 0;
  max-width: none;
  margin-top: -1px;
  overflow: visible;
}

.frost__icicle {
  stroke: rgba(255, 255, 255, 0.45);
  stroke-width: 0.45;
}

.frost__shine {
  stroke: rgba(255, 255, 255, 0.9);
  stroke-width: 0.6;
  stroke-linecap: round;
}

/* A bead of meltwater slides down a long icicle and drops off its tip. */
.frost__bead {
  fill: #ffffff;
  opacity: 0;
  animation: frost-bead 11s ease-in infinite;
}

@keyframes frost-bead {
  0%, 84% { opacity: 0; transform: translateY(0); }
  86% { opacity: 0.95; }
  95% { opacity: 0.9; transform: translateY(var(--fall)); }
  100% { opacity: 0; transform: translateY(calc(var(--fall) + 5px)); }
}

:root[data-theme='light'] .frost__icicle {
  stroke: rgba(100, 145, 210, 0.55);
}

@media (prefers-reduced-motion: reduce) {
  .frost__bead {
    display: none;
  }
}
</style>
