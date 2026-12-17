<script setup>
// Snow lying on the top edge of a box, drawn for its width and corners
// (snowShapes.snowDrifts): separate drifts with bare edge between them, each
// casting a soft shadow on the box, packed snow shading from a bright crust
// to a cool underside, loose crumbs in the gaps and the odd grain that
// catches the light. When it first appears it settles onto the edge.
import { computed, useId } from 'vue'
import { snowDrifts } from './snowShapes'

const props = defineProps({
  width: { type: Number, required: true },
  left: { type: Number, default: 16 },
  right: { type: Number, default: 16 },
  seed: { type: Number, default: 1 },
  depth: { type: Number, default: undefined },
  coverage: { type: Number, default: 0.62 }
})

const id = useId()
const snow = computed(() => snowDrifts(Math.round(props.width), {
  seed: props.seed,
  left: props.left,
  right: props.right,
  depth: props.depth,
  coverage: props.coverage
}))
const box = computed(() => {
  const w = Math.round(props.width)
  const { rise, drop } = snow.value
  return { w, rise, drop, h: rise + drop, viewBox: `0 ${-rise} ${w} ${rise + drop}` }
})
</script>

<template>
  <svg class="drifts" :width="box.w" :height="box.h" :viewBox="box.viewBox" :style="{ top: `${-box.rise}px` }" aria-hidden="true" focusable="false">
    <defs>
      <linearGradient :id="`${id}-snow`" gradientUnits="userSpaceOnUse" x1="0" :y1="-box.rise" x2="0" :y2="box.drop">
        <stop offset="0" class="drifts__c0" />
        <stop :offset="box.rise / box.h * 0.7" class="drifts__c1" />
        <stop :offset="box.rise / box.h" class="drifts__c2" />
        <stop offset="1" class="drifts__c3" />
      </linearGradient>
      <filter :id="`${id}-soft`" x="-5%" y="-60%" width="110%" height="260%">
        <feGaussianBlur stdDeviation="1.6" />
      </filter>
    </defs>
    <g v-for="(drift, index) in snow.drifts" :key="index" class="drifts__drift" :style="{ animationDelay: `${index * 70}ms` }">
      <path class="drifts__shadow" :d="drift.d" :filter="`url(#${id}-soft)`" />
      <path class="drifts__snow" :d="drift.d" :fill="`url(#${id}-snow)`" />
      <path class="drifts__base" :d="drift.base" />
      <path class="drifts__crust" :d="drift.crust" />
      <path v-for="(glint, g) in drift.glints" :key="g" class="drifts__glint" :d="`M ${glint.x} ${glint.y - 2.2} L ${glint.x + 0.5} ${glint.y - 0.5} L ${glint.x + 2.2} ${glint.y} L ${glint.x + 0.5} ${glint.y + 0.5} L ${glint.x} ${glint.y + 2.2} L ${glint.x - 0.5} ${glint.y + 0.5} L ${glint.x - 2.2} ${glint.y} L ${glint.x - 0.5} ${glint.y - 0.5} Z`" :style="{ animationDelay: `${glint.delay}s` }" />
    </g>
    <path v-for="(crumb, index) in snow.crumbs" :key="`c${index}`" class="drifts__crumb" :d="crumb.d" :fill="`url(#${id}-snow)`" />
  </svg>
</template>

<style scoped>
.drifts {
  position: absolute;
  left: 0;
  display: block;
  max-width: none;
  overflow: visible;
}

/* Bright snow; the cool shade only where it meets the edge and on the
   sliver hanging over it. */
.drifts__c0 { stop-color: #ffffff; }
.drifts__c1 { stop-color: #fbfdff; }
.drifts__c2 { stop-color: #e6eefa; }
.drifts__c3 { stop-color: #c9d8ef; }

/* The drift's shadow on the box, a little below it. */
.drifts__shadow {
  fill: rgba(0, 6, 20, 0.42);
  transform: translateY(1.8px);
}

.drifts__base {
  fill: none;
  stroke: rgba(170, 195, 232, 0.5);
  stroke-width: 0.5;
}

.drifts__crust {
  fill: none;
  stroke: #ffffff;
  stroke-width: 0.9;
  stroke-linecap: round;
  opacity: 0.95;
}

.drifts__glint {
  fill: #ffffff;
  opacity: 0;
  transform-box: fill-box;
  transform-origin: center;
  animation: drifts-glint 9s ease-in-out infinite;
}

@keyframes drifts-glint {
  0%, 88%, 100% { opacity: 0; transform: scale(0.4); }
  93% { opacity: 1; transform: scale(1); }
}

/* Settling: each drift grows up from the edge, one after another. */
.drifts__drift {
  transform-box: fill-box;
  transform-origin: 50% 100%;
  animation: drifts-settle 900ms var(--ease-out) backwards;
}

@keyframes drifts-settle {
  from { opacity: 0; transform: translateY(-6px) scaleY(0.2); }
  60% { opacity: 1; }
}

:root[data-theme='light'] .drifts__shadow {
  fill: rgba(30, 60, 120, 0.2);
}

:root[data-theme='light'] .drifts__snow,
:root[data-theme='light'] .drifts__crumb {
  stroke: rgba(130, 160, 214, 0.6);
  stroke-width: 0.7;
}

:root[data-theme='light'] .drifts__c3 { stop-color: #d7e2f4; }

/* The red and New Year palettes warm the light page (--c-bg #f7f1f2): the
   blue shade, outline and shadow read there as grime. They take the page's
   own warm ink (84, 16, 30, as --c-line) instead; the snow stays white. */
:root[data-season='winter']:is([data-palette='red'], [data-palette='xmas'])[data-theme='light'] .drifts__shadow {
  fill: rgba(84, 16, 30, 0.14);
}

:root[data-season='winter']:is([data-palette='red'], [data-palette='xmas'])[data-theme='light'] .drifts__snow,
:root[data-season='winter']:is([data-palette='red'], [data-palette='xmas'])[data-theme='light'] .drifts__crumb {
  stroke: rgba(150, 105, 116, 0.5);
}

:root[data-season='winter']:is([data-palette='red'], [data-palette='xmas'])[data-theme='light'] .drifts__base {
  stroke: rgba(170, 130, 140, 0.45);
}

:root[data-season='winter']:is([data-palette='red'], [data-palette='xmas'])[data-theme='light'] .drifts__c2 { stop-color: #f3eef0; }
:root[data-season='winter']:is([data-palette='red'], [data-palette='xmas'])[data-theme='light'] .drifts__c3 { stop-color: #e6dce0; }

@media (prefers-reduced-motion: reduce) {
  .drifts__drift { animation: none; }
  .drifts__glint { animation: none; }
}
</style>
