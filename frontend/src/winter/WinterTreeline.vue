<script setup>
// A snowy fir wood standing on the footer panel's top edge (firs.js): a
// clump by each corner, rising towards it, three rows deep — far firs in the
// haze, a back row, a richer front row — standing in a bank of snow that
// lies on the flat of the edge and ends before the corner curves away. The
// rest of the edge, between the clumps, has its own scattered drifts. The
// tallest fir of each clump is dressed with lights wound round it; the
// right one has a star and a few presents half buried at its foot, and the
// lights tint the snow around them.
//
// The wood itself is one still picture; the lights and the star twinkle on
// layers of their own, so the browser only ever fades those (no repaints).
import { computed, onBeforeUnmount, onMounted, ref, useId } from 'vue'
import SnowDrifts from './SnowDrifts.vue'
import { forest } from './firs'
import { edgeY, seeded, smoothPath } from './snowShapes'

const root = ref(null)
const width = ref(0)
const radius = ref(30)
const id = useId()
let observer = null

const RISE = 124
const DROP = 10
const LIGHTS = ['#ff4d5e', '#ffd166', '#6fb6ff', '#5ee08f', '#ff9f43']

const scene = computed(() => {
  const w = width.value
  if (!w) return null
  const r = radius.value
  const wood = forest(w, { radius: r, height: w < 520 ? 60 : 92 })
  const random = seeded(4242)

  // A bank of snow under each clump, lying on the edge: deepest towards the
  // corner where the firs are tallest, with a long tail inwards.
  const banks = wood.clumps.map(([from, to, side]) => {
    const a = Math.max(r + 2, from - 24)
    const b = Math.min(w - r - 2, to + 24)
    const steps = Math.round((b - a) / 5)
    const lumps = Array.from({ length: 3 + Math.floor((b - a) / 50) }, () => ({ at: random(), size: 0.12 + random() * 0.3, width: 0.04 + random() * 0.08 }))
    const top = []
    const bottom = []
    for (let i = 0; i <= steps; i += 1) {
      const u = i / steps
      const x = a + (b - a) * u
      const corner = side < 0 ? 1 - u : u
      const lump = lumps.reduce((sum, item) => sum + item.size * Math.exp(-(((u - item.at) / item.width) ** 2)), 0)
      const t = 14 * Math.sin(Math.PI * u) ** 0.4 * (0.5 + 0.5 * corner ** 0.7) * (0.8 + lump)
      top.push([x, edgeY(x, w, r, r) - t])
      bottom.push([x, edgeY(x, w, r, r) + 1.6 + Math.sin(Math.PI * u) * 0.8])
    }
    return {
      d: `${smoothPath(top)}${smoothPath([...bottom].reverse(), { move: false })} Z`,
      crust: smoothPath(top.slice(2, -2)),
      from: a,
      to: b
    }
  })

  // Lights wound round each dressed fir, front side only, in three groups
  // that twinkle in turn.
  const lights = []
  wood.dressed.forEach((tree, d) => {
    const count = Math.round(tree.h * 0.52)
    for (let i = 0; i < count; i += 1) {
      const t = 0.1 + (i / (count - 1)) * 0.82
      const [x, y, front] = tree.spiral(t, tree.h > 70 ? 3.3 : 2.6, 0.4 + d)
      if (front) lights.push({ x, y, color: LIGHTS[(i + d * 2) % LIGHTS.length], group: i % 3 })
    }
  })

  const crowned = wood.dressed.at(-1)
  const [, , side] = wood.clumps.at(-1)
  const gifts = [
    { at: 0.34, w: 13, h: 11, body: '#d9283a', ribbon: '#ffd166' },
    { at: 0.5, w: 10, h: 8, body: '#2a6fe0', ribbon: '#eef4ff' },
    { at: 0.63, w: 8, h: 6.5, body: '#1f8a52', ribbon: '#ffd166' }
  ]
  const presents = crowned
    ? gifts.map((gift) => ({ ...gift, x: crowned.crown[0] - side * crowned.h * gift.at }))
    : []

  // The snow between the clumps gets its own drifts.
  const first = banks[0]
  const last = banks.at(-1)
  const edge = banks.length > 1
    ? { x: first.to, width: last.from - first.to, left: 0, right: 0 }
    : { x: 0, width: first.from, left: r, right: 0 }

  return { wood, banks, lights, presents, edge, star: crowned ? crowned.crown : null }
})

onMounted(() => {
  const panel = root.value?.parentElement
  if (!panel) return
  const read = () => {
    width.value = panel.offsetWidth
    radius.value = parseFloat(getComputedStyle(panel).borderTopLeftRadius) || 30
  }
  observer = new ResizeObserver(read)
  observer.observe(panel)
  read()
})

onBeforeUnmount(() => observer?.disconnect())

function starPath(cx, cy, outer, inner) {
  const points = []
  for (let i = 0; i < 10; i += 1) {
    const r = i % 2 ? inner : outer
    const a = -Math.PI / 2 + (i * Math.PI) / 5
    points.push(`${(cx + Math.cos(a) * r).toFixed(2)} ${(cy + Math.sin(a) * r).toFixed(2)}`)
  }
  return `M ${points.join(' L ')} Z`
}

const box = computed(() => ({ width: width.value, height: RISE + DROP, viewBox: `0 ${-RISE} ${width.value} ${RISE + DROP}` }))
</script>

<template>
  <span ref="root" class="wood" aria-hidden="true">
    <svg v-if="scene" class="wood__layer" v-bind="box" focusable="false">
      <defs>
        <linearGradient :id="`${id}-front`" x1="0" y1="0" x2="1" y2="0">
          <stop offset="0" stop-color="#3f7f5a" />
          <stop offset="0.48" stop-color="#22573c" />
          <stop offset="1" stop-color="#103222" />
        </linearGradient>
        <linearGradient :id="`${id}-back`" x1="0" y1="0" x2="1" y2="0">
          <stop offset="0" stop-color="#4b7a72" />
          <stop offset="0.5" stop-color="#2c524d" />
          <stop offset="1" stop-color="#1c3a38" />
        </linearGradient>
        <linearGradient :id="`${id}-snow`" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stop-color="#ffffff" />
          <stop offset="0.7" stop-color="#eef4fc" />
          <stop offset="1" stop-color="#c9d8ef" />
        </linearGradient>
        <linearGradient :id="`${id}-bank`" gradientUnits="userSpaceOnUse" x1="0" y1="-16" x2="0" y2="3">
          <stop offset="0" stop-color="#ffffff" />
          <stop offset="0.75" stop-color="#eef4fc" />
          <stop offset="1" stop-color="#c7d6ee" />
        </linearGradient>
        <radialGradient :id="`${id}-warm`">
          <stop offset="0" stop-color="#ffcf8a" stop-opacity="0.5" />
          <stop offset="0.55" stop-color="#ffb35c" stop-opacity="0.16" />
          <stop offset="1" stop-color="#ffb35c" stop-opacity="0" />
        </radialGradient>
        <filter :id="`${id}-blur`" x="-20%" y="-50%" width="140%" height="200%">
          <feGaussianBlur stdDeviation="1.2" />
        </filter>
      </defs>

      <!-- Far firs, in the haze. -->
      <g class="wood__far">
        <g v-for="(tree, t) in scene.wood.far" :key="`a${t}`">
          <g v-for="(tier, k) in [...tree.tiers].reverse()" :key="k">
            <path class="wood__fartier" :d="tier.d" />
            <path class="wood__farsnow" :d="tier.snow" />
          </g>
        </g>
      </g>

      <!-- The back row, each whorl hanging over the one below. -->
      <g class="wood__back">
        <g v-for="(tree, t) in scene.wood.back" :key="`b${t}`">
          <g v-for="(tier, k) in [...tree.tiers].reverse()" :key="k">
            <path class="wood__under" :d="tier.shadow" :filter="`url(#${id}-blur)`" />
            <path :d="tier.d" :fill="`url(#${id}-back)`" />
            <path class="wood__snow" :d="tier.snow" :fill="`url(#${id}-snow)`" />
          </g>
        </g>
      </g>

      <!-- The front row. -->
      <g v-for="(tree, t) in scene.wood.front" :key="`f${t}`">
        <rect class="wood__trunk" :x="tree.trunk.x" :y="tree.trunk.y" :width="tree.trunk.w" :height="tree.trunk.h" />
        <g v-for="(tier, k) in [...tree.tiers].reverse()" :key="k">
          <path class="wood__under" :d="tier.shadow" :filter="`url(#${id}-blur)`" />
          <path :d="tier.d" :fill="`url(#${id}-front)`" />
          <path class="wood__snow" :d="tier.snow" :fill="`url(#${id}-snow)`" />
          <ellipse v-for="(tip, i) in tier.tips" :key="i" class="wood__tipsnow" :cx="tip[0]" :cy="tip[1]" :rx="1.6" :ry="0.9" />
        </g>
      </g>

      <!-- The bank they stand in, lit warm under the dressed firs. -->
      <g v-for="(bank, i) in scene.banks" :key="`k${i}`">
        <path class="wood__bankshadow" :d="bank.d" :filter="`url(#${id}-blur)`" />
        <path class="wood__bank" :d="bank.d" :fill="`url(#${id}-bank)`" />
        <path class="wood__crust" :d="bank.crust" />
      </g>

      <!-- Presents at the crowned fir's foot, in front of the bank, sunk in
           the snow a little. -->
      <g v-for="(gift, i) in scene.presents" :key="`p${i}`">
        <rect :x="gift.x - gift.w / 2" :y="-gift.h + 1.5" :width="gift.w" :height="gift.h" rx="1" :fill="gift.body" />
        <rect class="wood__lid" :x="gift.x - gift.w / 2 - 0.8" :y="-gift.h" :width="gift.w + 1.6" height="2.8" rx="0.8" :fill="gift.body" />
        <rect :x="gift.x - 0.8" :y="-gift.h" width="1.6" :height="gift.h + 1.5" :fill="gift.ribbon" />
        <path :d="`M ${gift.x} ${-gift.h} C ${gift.x - 3.6} ${-gift.h - 4}, ${gift.x - 4.4} ${-gift.h + 0.4}, ${gift.x} ${-gift.h} C ${gift.x + 3.6} ${-gift.h - 4}, ${gift.x + 4.4} ${-gift.h + 0.4}, ${gift.x} ${-gift.h} Z`" :fill="gift.ribbon" />
        <ellipse class="wood__drift" :cx="gift.x + 0.6" cy="1.2" :rx="gift.w * 0.72" ry="2.6" />
      </g>
      <ellipse
        v-for="(tree, i) in scene.wood.dressed"
        :key="`w${i}`"
        class="wood__warm"
        :cx="tree.crown[0]"
        :cy="-tree.h * 0.26"
        :rx="tree.h * 0.42"
        :ry="tree.h * 0.34"
        :fill="`url(#${id}-warm)`"
      />
    </svg>

    <!-- The lights, a layer per group, and the star. (Each layer is an
         <svg> of its own, created whole, so its children are SVG.) -->
    <template v-if="scene">
      <svg v-for="group in 3" :key="`g${group}`" class="wood__layer wood__lights" :style="{ animationDelay: `${(group - 1) * -1.1}s` }" v-bind="box" focusable="false">
        <g v-for="(light, i) in scene.lights.filter((item) => item.group === group - 1)" :key="i">
          <circle :cx="light.x" :cy="light.y" r="4.4" :fill="light.color" class="wood__bloom" />
          <circle :cx="light.x" :cy="light.y" r="1.35" :fill="light.color" />
          <circle :cx="light.x - 0.35" :cy="light.y - 0.35" r="0.5" fill="#fff" opacity="0.85" />
        </g>
      </svg>
    </template>
    <svg v-if="scene?.star" class="wood__layer wood__star" v-bind="box" focusable="false">
      <defs>
        <radialGradient :id="`${id}-halo`">
          <stop offset="0" stop-color="#ffe7a3" stop-opacity="0.75" />
          <stop offset="0.4" stop-color="#ffd166" stop-opacity="0.22" />
          <stop offset="1" stop-color="#ffd166" stop-opacity="0" />
        </radialGradient>
        <radialGradient :id="`${id}-gold`" cx="0.4" cy="0.35" r="0.7">
          <stop offset="0" stop-color="#fff6cf" />
          <stop offset="0.5" stop-color="#ffd166" />
          <stop offset="1" stop-color="#e09a1a" />
        </radialGradient>
      </defs>
      <circle :cx="scene.star[0]" :cy="scene.star[1] - 3" r="15" :fill="`url(#${id}-halo)`" />
      <path class="wood__rays" :d="`M ${scene.star[0]} ${scene.star[1] - 15} V ${scene.star[1] + 9} M ${scene.star[0] - 12} ${scene.star[1] - 3} H ${scene.star[0] + 12}`" />
      <path :d="starPath(scene.star[0], scene.star[1] - 3, 6.2, 2.6)" :fill="`url(#${id}-gold)`" />
    </svg>

    <!-- Scattered drifts on the edge between the clumps. -->
    <span v-if="scene && scene.edge.width > 40" class="wood__edge" :style="{ left: `${scene.edge.x}px` }">
      <SnowDrifts :width="scene.edge.width" :left="scene.edge.left" :right="scene.edge.right" :seed="1312" :depth="6" :coverage="0.5" />
    </span>
  </span>
</template>

<style scoped>
.wood {
  position: absolute;
  top: 0;
  left: 0;
  right: 0;
  height: 0;
  pointer-events: none;
}

.wood__layer {
  position: absolute;
  top: -124px;
  left: 0;
  display: block;
  max-width: none;
  overflow: visible;
}

.wood__edge {
  position: absolute;
  top: 0;
}

.wood__fartier {
  fill: #1e3d50;
}

.wood__farsnow {
  fill: #b9cbe0;
}

.wood__far {
  opacity: 0.7;
}

.wood__back {
  opacity: 0.92;
}

.wood__trunk {
  fill: #3a281b;
}

.wood__under {
  fill: none;
  stroke: rgba(0, 10, 6, 0.55);
  stroke-width: 2.2;
  transform: translateY(1.4px);
}

.wood__snow {
  stroke: rgba(255, 255, 255, 0.6);
  stroke-width: 0.35;
}

.wood__tipsnow {
  fill: #f4f8ff;
}

.wood__bankshadow {
  fill: rgba(0, 6, 20, 0.5);
  transform: translateY(2px);
}

.wood__crust {
  fill: none;
  stroke: #ffffff;
  stroke-width: 0.9;
}

.wood__lid {
  filter: brightness(1.12);
}

.wood__drift {
  fill: #f4f8ff;
}

.wood__warm {
  mix-blend-mode: screen;
}

.wood__bloom {
  opacity: 0.32;
}

.wood__lights {
  animation: wood-twinkle 3.3s ease-in-out infinite;
}

@keyframes wood-twinkle {
  0%, 100% { opacity: 0.5; }
  50% { opacity: 1; }
}

.wood__rays {
  fill: none;
  stroke: #fff3c4;
  stroke-width: 0.7;
  stroke-linecap: round;
  opacity: 0.6;
}

.wood__star {
  animation: wood-star 4.5s ease-in-out infinite;
}

@keyframes wood-star {
  0%, 100% { opacity: 0.82; }
  50% { opacity: 1; }
}

:root[data-theme='light'] .wood__bank {
  stroke: rgba(130, 160, 214, 0.6);
  stroke-width: 0.7;
}

:root[data-theme='light'] .wood__bankshadow {
  fill: rgba(30, 60, 120, 0.2);
}

:root[data-theme='light'] .wood__fartier {
  fill: #7d9bb5;
}

:root[data-theme='light'] .wood__farsnow {
  fill: #eef3fa;
}

:root[data-theme='light'] .wood__far {
  opacity: 0.55;
}

:root[data-theme='light'] .wood__warm {
  mix-blend-mode: multiply;
  opacity: 0.35;
}

@media (prefers-reduced-motion: reduce) {
  .wood__lights,
  .wood__star {
    animation: none;
  }
}
</style>
