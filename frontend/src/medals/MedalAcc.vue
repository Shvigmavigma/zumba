<script setup>
// ACC champion, one season per medal: a racing shield of carbon fibre, the
// GT3 world of Assetto Corsa Competizione. A diagonal twill weave under a
// glossy clear coat, set in a machined rim; raised in metal on it a GT3
// rear wing (main plane, Gurney flap, endplates, swan-neck mounts) over the
// letters ACC, as many stars as the season's number, and under them the
// season itself, S1 or S2, in the square italic figures of a racing number:
// enamel in the season's colour, outlined in the metal, a fine inline down
// every stroke. It hangs from a dark ribbon with a stripe in that colour.
//
// Season 1 is dark metal, worn and scratched, with blue; season 2 is gold
// with red.
//
// Two layers (MedalArt.vue stacks them): the still artwork, and a light
// sweep of its own on top, so a hover never redraws the metal.
import { computed, useId } from 'vue'
import { starPath } from './shapes'

const props = defineProps({
  season: { type: Number, default: 1 }
})

const uid = `acc-${useId()}`

const SEASONS = {
  1: {
    rim: ['#a7aeb7', '#50565e', '#2a2e34', '#1a1d21', '#41464e', '#868d96'],
    metal: ['#c2c8d0', '#5a6068', '#30343a'],
    accent: ['#2a5fd6', '#5d9bff', '#1d3f9a'],
    inline: '#e8f1ff',
    pin: '#9aa3ad',
    shadow: '#020304',
    worn: true
  },
  2: {
    rim: ['#fff6cf', '#f5c84c', '#d29a1c', '#9a6a0a', '#e2aa12', '#fff0b0'],
    metal: ['#fff8d8', '#ecbd36', '#8f620a'],
    accent: ['#a50f1c', '#ef3341', '#7d0b19'],
    inline: '#fff3d1',
    pin: '#f5c84c',
    shadow: '#1f1400',
    worn: false
  }
}

const look = computed(() => SEASONS[props.season] || SEASONS[1])
const stars = computed(() => {
  const n = Math.max(1, Math.min(3, props.season))
  return Array.from({ length: n }, (_, i) => starPath(100 + (i - (n - 1) / 2) * 13, 140, 4.2))
})

const SHIELD = 'M 42 124 H 158 Q 174 124 174 140 V 192 C 174 232, 142 260, 100 277 C 58 260, 26 232, 26 192 V 140 Q 26 124 42 124 Z'
const FIELD = 'M 45 131 H 155 Q 167 131 167 143 V 192 C 167 228, 139 253, 100 268.5 C 61 253, 33 228, 33 192 V 143 Q 33 131 45 131 Z'
const BAR = { x: 63, y: 103, width: 74, height: 14, rx: 7 }
// The rear wing: a cambered main plane, its Gurney flap, two endplates and
// two swan-neck mounts curving down from above the plane.
const WING_PLANE = 'M 50 159 C 66 149.5, 134 149.5, 150 159 L 150 163.5 C 134 156.5, 66 156.5, 50 163.5 Z'
const WING_FLAP = 'M 50 163.5 C 66 156.5, 134 156.5, 150 163.5'
const ENDPLATES = ['M 43.5 147 H 50.5 V 172 Q 47 175 43.5 172 Z', 'M 149.5 147 H 156.5 V 172 Q 153 175 149.5 172 Z']
const MOUNTS = 'M 80 155 C 80 145, 88 144, 88 152 C 88 163, 84 169, 84 176 M 120 155 C 120 145, 112 144, 112 152 C 112 163, 116 169, 116 176'
const LETTERS_Y = 211

// Carbon fibre, a 2×2 twill: in column i, row j the tow running down lies on
// top when (i + j) mod 4 is 0 or 1, the tow running across otherwise. Each
// floats over two and under two, a step further along every row, so the
// weave shows as diagonal lines, like a real carbon panel.
const CELL = 3
const TWILL = Array.from({ length: 16 }, (_, n) => {
  const i = n % 4
  const j = Math.floor(n / 4)
  return { x: i * CELL, y: j * CELL, down: (i + j) % 4 < 2 }
})

// The season mark. Each figure is one stroke along its centre line, laid
// three times: the metal outline (weight + 2 × rim), the enamel (weight) and
// the inline. Square, rounded figures like a racing number's, set leaning
// forward. Only S, 1 and 2 are drawn: a later season draws its figure here.
const MARK = { top: 218.5, bottom: 249, weight: 5.4, rim: 1.1, gap: 4.8, lean: -12 }
const HALF = MARK.weight / 2
const TOP = MARK.top + HALF
const BOTTOM = MARK.bottom - HALF
const MIDDLE = (TOP + BOTTOM) / 2
const GLYPHS = {
  S: {
    width: 18.5,
    draw(x) {
      const l = x + HALF
      const r = x + 18.5 - HALF
      const c = 3.6
      return `M ${r} ${TOP} H ${l + c} Q ${l} ${TOP} ${l} ${TOP + c} V ${MIDDLE - c} Q ${l} ${MIDDLE} ${l + c} ${MIDDLE} H ${r - c} Q ${r} ${MIDDLE} ${r} ${MIDDLE + c} V ${BOTTOM - c} Q ${r} ${BOTTOM} ${r - c} ${BOTTOM} H ${l}`
    }
  },
  1: {
    width: 5.6 + MARK.weight,
    draw(x) {
      const stem = x + HALF + 5.6
      return `M ${x + HALF} ${TOP + 2.2} L ${stem - 1.8} ${TOP} Q ${stem} ${TOP} ${stem} ${TOP + 1.8} V ${BOTTOM}`
    }
  },
  2: {
    width: 19,
    draw(x) {
      const l = x + HALF
      const r = x + 19 - HALF
      const c = 3.6
      return `M ${l} ${TOP} H ${r - c} Q ${r} ${TOP} ${r} ${TOP + c} V ${MIDDLE - 3} Q ${r} ${MIDDLE + 0.5} ${r - 3} ${MIDDLE + 2.5} L ${l} ${BOTTOM} H ${r}`
    }
  }
}
const LEAN = `translate(100 ${MIDDLE}) skewX(${MARK.lean}) translate(-100 ${-MIDDLE})`

const mark = computed(() => {
  const glyphs = [...`S${props.season}`].map((char) => GLYPHS[char]).filter(Boolean)
  const width = glyphs.reduce((sum, glyph) => sum + glyph.width, 0) + MARK.gap * (glyphs.length - 1)
  let x = 100 - width / 2
  return glyphs.map((glyph) => {
    const d = glyph.draw(x)
    x += glyph.width + MARK.gap
    return d
  }).join(' ')
})

// Wear on the dark metal: hairline scratches that catch the light, each
// with a darker groove beside it. Scattered at random from a fixed seed, so
// the medal is scratched the same wherever it shows, and drawn only where
// there is metal (the clip "worn" below). Made once, on first use.
let wear = null
function scratches() {
  if (wear) return wear
  let seed = 20261203
  const random = () => {
    seed = (seed + 0x6d2b79f5) | 0
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed)
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
  const n = (value) => value.toFixed(1)
  const sets = { fine: '', mid: '', long: '' }
  for (let i = 0; i < 240; i += 1) {
    const x = 26 + random() * 148
    const y = 100 + random() * 177
    const kind = random()
    const set = kind < 0.62 ? 'fine' : kind < 0.92 ? 'mid' : 'long'
    const length = set === 'fine' ? 1.5 + random() * 3.5 : set === 'mid' ? 5 + random() * 7 : 12 + random() * 14
    // Most run one way, as wear from the same rubbing does; the rest anyhow.
    const angle = (random() < 0.6 ? -28 + (random() - 0.5) * 36 : random() * 180) * (Math.PI / 180)
    const dx = (Math.cos(angle) * length) / 2
    const dy = (Math.sin(angle) * length) / 2
    const bend = (random() - 0.5) * length * 0.18
    sets[set] += `M${n(x - dx)} ${n(y - dy)}Q${n(x - Math.sin(angle) * bend)} ${n(y + Math.cos(angle) * bend)} ${n(x + dx)} ${n(y + dy)}`
  }
  wear = { ...sets, all: sets.fine + sets.mid + sets.long }
  return wear
}
const worn = computed(() => (look.value.worn ? scratches() : null))
</script>

<template>
  <svg class="medal__art" viewBox="0 0 200 280" aria-hidden="true" focusable="false">
    <defs>
      <linearGradient :id="`${uid}-cloth`" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#0c0d10" />
        <stop offset="0.45" stop-color="#22252c" />
        <stop offset="1" stop-color="#16181d" />
      </linearGradient>
      <linearGradient :id="`${uid}-accent`" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" :stop-color="look.accent[2]" />
        <stop offset="0.5" :stop-color="look.accent[1]" />
        <stop offset="1" :stop-color="look.accent[0]" />
      </linearGradient>
      <linearGradient :id="`${uid}-enamel`" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" :stop-color="look.accent[1]" />
        <stop offset="0.55" :stop-color="look.accent[0]" />
        <stop offset="1" :stop-color="look.accent[2]" />
      </linearGradient>
      <linearGradient :id="`${uid}-satin`" x1="0" y1="0" x2="1" y2="0">
        <stop offset="0" stop-color="#000" stop-opacity="0.45" />
        <stop offset="0.2" stop-color="#000" stop-opacity="0" />
        <stop offset="0.44" stop-color="#fff" stop-opacity="0.16" />
        <stop offset="0.6" stop-color="#fff" stop-opacity="0" />
        <stop offset="1" stop-color="#000" stop-opacity="0.45" />
      </linearGradient>
      <pattern :id="`${uid}-twill`" width="4" height="7" patternUnits="userSpaceOnUse" patternTransform="skewX(-35)">
        <rect width="4" height="7" fill="#000" opacity="0" />
        <rect width="1.4" height="7" fill="#fff" opacity="0.05" />
      </pattern>
      <linearGradient :id="`${uid}-rim`" x1="0" y1="0" x2="1" y2="1">
        <stop v-for="(color, i) in look.rim" :key="i" :offset="i / (look.rim.length - 1)" :stop-color="color" />
      </linearGradient>
      <linearGradient :id="`${uid}-metal`" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" :stop-color="look.metal[0]" />
        <stop offset="0.5" :stop-color="look.metal[1]" />
        <stop offset="1" :stop-color="look.metal[2]" />
      </linearGradient>
      <linearGradient :id="`${uid}-bar`" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" :stop-color="look.rim[0]" />
        <stop offset="0.5" :stop-color="look.rim[2]" />
        <stop offset="1" :stop-color="look.rim[3]" />
      </linearGradient>
      <!-- Carbon fibre: each tow rounded across its width, the ones running
           down catching more light than the ones running across. -->
      <linearGradient :id="`${uid}-tow-down`" x1="0" y1="0" x2="1" y2="0">
        <stop offset="0" stop-color="#0b0c0f" />
        <stop offset="0.5" stop-color="#3c414b" />
        <stop offset="1" stop-color="#0b0c0f" />
      </linearGradient>
      <linearGradient :id="`${uid}-tow-across`" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#0e1013" />
        <stop offset="0.5" stop-color="#23262d" />
        <stop offset="1" stop-color="#0e1013" />
      </linearGradient>
      <pattern :id="`${uid}-carbon`" :width="CELL * 4" :height="CELL * 4" patternUnits="userSpaceOnUse">
        <rect
          v-for="cell in TWILL"
          :key="`${cell.x}-${cell.y}`"
          :x="cell.x"
          :y="cell.y"
          :width="CELL"
          :height="CELL"
          :fill="`url(#${uid}-tow-${cell.down ? 'down' : 'across'})`"
        />
      </pattern>
      <linearGradient :id="`${uid}-coat`" x1="0" y1="0" x2="0.7" y2="1">
        <stop offset="0" stop-color="#ffffff" stop-opacity="0.22" />
        <stop offset="0.38" stop-color="#ffffff" stop-opacity="0.04" />
        <stop offset="0.39" stop-color="#ffffff" stop-opacity="0" />
        <stop offset="1" stop-color="#000000" stop-opacity="0.35" />
      </linearGradient>
      <linearGradient :id="`${uid}-bevel`" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0" stop-color="#ffffff" stop-opacity="0.9" />
        <stop offset="0.5" stop-color="#ffffff" stop-opacity="0.1" />
        <stop offset="0.55" stop-color="#000000" stop-opacity="0.15" />
        <stop offset="1" stop-color="#000000" stop-opacity="0.6" />
      </linearGradient>
      <filter :id="`${uid}-cast`" x="-20%" y="-20%" width="140%" height="140%">
        <feGaussianBlur stdDeviation="0.9" />
      </filter>
      <!-- Where the metal is: the rim, the bar and the raised faces. -->
      <clipPath v-if="worn" :id="`${uid}-worn`">
        <path :d="`${SHIELD} ${FIELD}`" clip-rule="evenodd" />
        <rect v-bind="BAR" />
        <path v-for="(star, i) in stars" :key="`ws${i}`" :d="star" />
        <path :d="WING_PLANE" />
        <path v-for="(plate, i) in ENDPLATES" :key="`we${i}`" :d="plate" />
        <text x="100" :y="LETTERS_Y" text-anchor="middle" class="acc__letters">ACC</text>
      </clipPath>
    </defs>

    <!-- Dark ribbon with the season's stripe between two pinstripes. -->
    <path d="M 60 0 H 140 L 131 116 H 69 Z" :fill="`url(#${uid}-cloth)`" />
    <path d="M 89 0 H 111 L 109.5 116 H 90.5 Z" :fill="`url(#${uid}-accent)`" />
    <path d="M 85.6 0 L 87.4 116 M 114.4 0 L 112.6 116" :stroke="look.pin" stroke-width="1.5" />
    <path d="M 60 0 H 140 L 131 116 H 69 Z" :fill="`url(#${uid}-twill)`" />
    <path d="M 60 0 H 140 L 131 116 H 69 Z" :fill="`url(#${uid}-satin)`" />

    <!-- The ring and the bar, in the rim's metal. -->
    <circle cx="100" cy="121" r="5.6" fill="none" :stroke="`url(#${uid}-bar)`" stroke-width="3.2" />
    <rect v-bind="BAR" :fill="`url(#${uid}-bar)`" />
    <path d="M 69 106 H 131" stroke="#fff" stroke-opacity="0.8" stroke-width="1" stroke-linecap="round" />
    <path d="M 69 114.6 H 131" stroke="#000" stroke-opacity="0.35" stroke-width="0.8" stroke-linecap="round" />

    <!-- Machined rim, carbon field, clear coat. -->
    <path :d="SHIELD" :fill="`url(#${uid}-rim)`" stroke="#0b0c0f" stroke-opacity="0.7" stroke-width="1" />
    <path :d="SHIELD" fill="none" :stroke="`url(#${uid}-bevel)`" stroke-width="1.4" />
    <path :d="FIELD" fill="#07080a" transform="translate(0 0.8)" />
    <path :d="FIELD" :fill="`url(#${uid}-carbon)`" />
    <path :d="FIELD" :fill="`url(#${uid}-coat)`" />
    <path :d="FIELD" fill="none" stroke="#000" stroke-opacity="0.6" stroke-width="1.2" />

    <!-- Panel fasteners in the rim's top corners. -->
    <g v-for="x in [33.2, 166.8]" :key="x">
      <circle :cx="x" cy="131.2" r="2.6" :fill="`url(#${uid}-metal)`" stroke="#0b0c0f" stroke-opacity="0.6" stroke-width="0.5" />
      <path :d="`M ${x - 1.5} 131.2 H ${x + 1.5}`" stroke="#0b0c0f" stroke-opacity="0.65" stroke-width="0.7" />
    </g>

    <!-- Raised metal: cast shadow, lit edge, face. The season mark's
         outline is raised with the rest. -->
    <g :fill="look.shadow" opacity="0.8" :filter="`url(#${uid}-cast)`" transform="translate(1.1 1.6)">
      <path v-for="(star, i) in stars" :key="`ss${i}`" :d="star" />
      <path :d="WING_PLANE" />
      <path v-for="(plate, i) in ENDPLATES" :key="`se${i}`" :d="plate" />
      <path :d="MOUNTS" fill="none" :stroke="look.shadow" stroke-width="3.2" />
      <text x="100" :y="LETTERS_Y" text-anchor="middle" class="acc__letters">ACC</text>
      <path :d="mark" :transform="LEAN" fill="none" :stroke="look.shadow" :stroke-width="MARK.weight + MARK.rim * 2" stroke-linecap="square" stroke-linejoin="round" />
    </g>
    <g fill="#ffffff" opacity="0.7" transform="translate(-0.5 -0.6)">
      <path v-for="(star, i) in stars" :key="`sh${i}`" :d="star" />
      <path :d="WING_PLANE" />
      <path v-for="(plate, i) in ENDPLATES" :key="`eh${i}`" :d="plate" />
      <path :d="MOUNTS" fill="none" stroke="#ffffff" stroke-width="3.2" />
      <text x="100" :y="LETTERS_Y" text-anchor="middle" class="acc__letters">ACC</text>
      <path :d="mark" :transform="LEAN" fill="none" stroke="#ffffff" :stroke-width="MARK.weight + MARK.rim * 2" stroke-linecap="square" stroke-linejoin="round" />
    </g>
    <g :fill="`url(#${uid}-metal)`">
      <path v-for="(star, i) in stars" :key="`sf${i}`" :d="star" />
      <path :d="MOUNTS" fill="none" :stroke="`url(#${uid}-metal)`" stroke-width="3.2" stroke-linecap="round" />
      <path :d="WING_PLANE" />
      <path v-for="(plate, i) in ENDPLATES" :key="`ef${i}`" :d="plate" />
      <text x="100" :y="LETTERS_Y" text-anchor="middle" class="acc__letters">ACC</text>
      <path :d="mark" :transform="LEAN" fill="none" :stroke="`url(#${uid}-metal)`" :stroke-width="MARK.weight + MARK.rim * 2" stroke-linecap="square" stroke-linejoin="round" />
    </g>
    <path :d="WING_FLAP" fill="none" :stroke="look.accent[1]" stroke-width="1.2" stroke-linecap="round" />
    <path d="M 60 156.4 C 76 152.2, 124 152.2, 140 156.4" fill="none" :stroke="look.metal[0]" stroke-opacity="0.9" stroke-width="0.8" stroke-linecap="round" />

    <!-- Scratches, on the dark metal only. -->
    <g v-if="worn" :clip-path="`url(#${uid}-worn)`" fill="none" stroke-linecap="round">
      <path :d="worn.all" stroke="#000" stroke-opacity="0.55" stroke-width="0.5" transform="translate(0.3 0.45)" />
      <path :d="worn.fine" stroke="#dfe6ee" stroke-opacity="0.42" stroke-width="0.5" />
      <path :d="worn.mid" stroke="#e7edf4" stroke-opacity="0.62" stroke-width="0.62" />
      <path :d="worn.long" stroke="#f3f6fa" stroke-opacity="0.8" stroke-width="0.8" />
    </g>

    <!-- The season: enamel in the outline, a fine inline down its middle. -->
    <g :transform="LEAN" fill="none" stroke-linejoin="round">
      <path :d="mark" :stroke="`url(#${uid}-enamel)`" :stroke-width="MARK.weight" stroke-linecap="square" />
      <path :d="mark" :stroke="look.inline" stroke-width="0.9" stroke-linecap="butt" />
    </g>
  </svg>

  <svg class="medal__sheen" viewBox="0 0 200 280" aria-hidden="true" focusable="false">
    <defs>
      <clipPath :id="`${uid}-clip`"><path :d="SHIELD" /></clipPath>
      <linearGradient :id="`${uid}-sweep`" x1="0" y1="0" x2="1" y2="0">
        <stop offset="0" stop-color="#fff" stop-opacity="0" />
        <stop offset="0.5" stop-color="#ffffff" stop-opacity="0.6" />
        <stop offset="1" stop-color="#fff" stop-opacity="0" />
      </linearGradient>
    </defs>
    <g :clip-path="`url(#${uid}-clip)`">
      <rect class="medal__sweep" x="-70" y="110" width="56" height="190" :fill="`url(#${uid}-sweep)`" />
    </g>
  </svg>
</template>

<style>
.acc__letters {
  font-family: var(--font-display);
  font-size: 38px;
  font-weight: 800;
  letter-spacing: 1px;
}
</style>
