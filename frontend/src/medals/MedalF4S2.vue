<script setup>
// Champion of BMRL Formula 4, season 2, after the league's own sketch: a gold
// plate cut as an octagon, held at its corners by four gunmetal brackets with
// chrome bolts like a plaque on a dashboard, hanging from a ribbon in the
// league's blue and white. Engraved deep into the brushed gold: F4 large, S2,
// a cup and a laurel "V".
//
// Two layers (MedalArt.vue stacks them): the still artwork with its filters,
// and a light sweep of its own on top, so a hover never redraws the metal.
import { useId } from 'vue'
import { octagon, roundedPath } from './shapes'

const uid = `f4-${useId()}`
const box = [20, 128, 180, 276, 28]
const outline = roundedPath(octagon(...box), 5)
const face = roundedPath(octagon(...box, 8), 3.5)
const border = roundedPath(octagon(...box, 15), 2.5)

// Brackets stick out of the chamfers' middles, half under the plate.
const BRACKETS = [
  { cx: 34, cy: 142, nx: -1, ny: -1, angle: 45 },
  { cx: 166, cy: 142, nx: 1, ny: -1, angle: -45 },
  { cx: 166, cy: 262, nx: 1, ny: 1, angle: 45 },
  { cx: 34, cy: 262, nx: -1, ny: 1, angle: -45 }
].map(({ cx, cy, nx, ny, angle }) => ({
  x: cx + nx * 4.4,
  y: cy + ny * 4.4,
  bx: cx + nx * 7.4,
  by: cy + ny * 7.4,
  angle
}))

const HEX = Array.from({ length: 6 }, (_, i) => {
  const a = (Math.PI / 3) * i + Math.PI / 6
  return `${(Math.cos(a) * 3.6).toFixed(2)},${(Math.sin(a) * 3.6).toFixed(2)}`
}).join(' ')

// A laurel "V": two sprigs meeting at the bottom.
const LEAVES = [
  [138.5, 196, -38], [135.5, 188, -26], [134, 179.5, -12],
  [153.5, 196, 38], [156.5, 188, 26], [158, 179.5, 12],
  [143, 199.5, -62], [149, 199.5, 62]
]
</script>

<template>
  <svg class="medal__art" viewBox="0 0 200 280" aria-hidden="true" focusable="false">
    <defs>
      <linearGradient :id="`${uid}-blue`" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#0a2463" />
        <stop offset="0.35" stop-color="#1652d8" />
        <stop offset="0.75" stop-color="#2a63e8" />
        <stop offset="1" stop-color="#0f3aa6" />
      </linearGradient>
      <linearGradient :id="`${uid}-white`" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#b9c3d6" />
        <stop offset="0.4" stop-color="#f6f8fc" />
        <stop offset="1" stop-color="#d7deea" />
      </linearGradient>
      <linearGradient :id="`${uid}-satin`" x1="0" y1="0" x2="1" y2="0">
        <stop offset="0" stop-color="#000" stop-opacity="0.42" />
        <stop offset="0.2" stop-color="#000" stop-opacity="0" />
        <stop offset="0.44" stop-color="#fff" stop-opacity="0.2" />
        <stop offset="0.6" stop-color="#fff" stop-opacity="0" />
        <stop offset="1" stop-color="#000" stop-opacity="0.42" />
      </linearGradient>
      <pattern :id="`${uid}-weave`" width="2.2" height="4" patternUnits="userSpaceOnUse">
        <rect width="1" height="4" fill="#000" opacity="0.16" />
      </pattern>
      <linearGradient :id="`${uid}-gold-bar`" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#fff3b8" />
        <stop offset="0.45" stop-color="#e2aa12" />
        <stop offset="1" stop-color="#7a5406" />
      </linearGradient>
      <linearGradient :id="`${uid}-rim`" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0" stop-color="#fff6cf" />
        <stop offset="0.22" stop-color="#f5c84c" />
        <stop offset="0.5" stop-color="#c9921a" />
        <stop offset="0.78" stop-color="#7a5406" />
        <stop offset="1" stop-color="#4a3103" />
      </linearGradient>
      <linearGradient :id="`${uid}-face`" x1="0.1" y1="0" x2="0.9" y2="1">
        <stop offset="0" stop-color="#fbe596" />
        <stop offset="0.32" stop-color="#ecbd36" />
        <stop offset="0.68" stop-color="#c48d14" />
        <stop offset="1" stop-color="#8f620a" />
      </linearGradient>
      <radialGradient :id="`${uid}-glow`" cx="0.28" cy="0.2" r="0.75">
        <stop offset="0" stop-color="#fffbe6" stop-opacity="0.62" />
        <stop offset="0.55" stop-color="#fffbe6" stop-opacity="0.08" />
        <stop offset="1" stop-color="#fffbe6" stop-opacity="0" />
      </radialGradient>
      <linearGradient :id="`${uid}-bevel`" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0" stop-color="#fffbe6" stop-opacity="0.95" />
        <stop offset="0.5" stop-color="#fffbe6" stop-opacity="0.15" />
        <stop offset="0.55" stop-color="#3d2802" stop-opacity="0.2" />
        <stop offset="1" stop-color="#3d2802" stop-opacity="0.75" />
      </linearGradient>
      <linearGradient :id="`${uid}-groove`" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#4a3103" />
        <stop offset="1" stop-color="#8a6614" />
      </linearGradient>
      <linearGradient :id="`${uid}-steel`" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0" stop-color="#7c8596" />
        <stop offset="0.5" stop-color="#3a414d" />
        <stop offset="1" stop-color="#1c2027" />
      </linearGradient>
      <radialGradient :id="`${uid}-bolt`" cx="0.35" cy="0.3" r="0.8">
        <stop offset="0" stop-color="#ffffff" />
        <stop offset="0.45" stop-color="#c3cbd6" />
        <stop offset="1" stop-color="#5b6576" />
      </radialGradient>

      <!-- Brushed metal: fine horizontal streaks over the gold. -->
      <filter :id="`${uid}-brush`" x="0" y="0" width="100%" height="100%" color-interpolation-filters="sRGB">
        <feTurbulence type="fractalNoise" baseFrequency="0.006 0.95" numOctaves="2" seed="7" result="noise" />
        <feColorMatrix in="noise" type="matrix" values="0 0 0 0 1  0 0 0 0 0.96  0 0 0 0 0.82  0.9 0 0 0 -0.38" result="streaks" />
        <feComposite in="streaks" in2="SourceGraphic" operator="in" result="lit" />
        <feMerge>
          <feMergeNode in="SourceGraphic" />
          <feMergeNode in="lit" />
        </feMerge>
      </filter>
      <!-- Engraving: the groove's upper-left wall in shadow. -->
      <filter :id="`${uid}-engrave`" x="-10%" y="-10%" width="120%" height="120%" color-interpolation-filters="sRGB">
        <feOffset in="SourceAlpha" dx="1.1" dy="1.4" result="shift" />
        <feComposite in="SourceAlpha" in2="shift" operator="out" result="wall" />
        <feGaussianBlur in="wall" stdDeviation="0.45" result="soft" />
        <feFlood flood-color="#1c1200" flood-opacity="0.9" />
        <feComposite in2="soft" operator="in" result="shade" />
        <feMerge>
          <feMergeNode in="SourceGraphic" />
          <feMergeNode in="shade" />
        </feMerge>
      </filter>
    </defs>

    <!-- Ribbon in the league's blue and white, running up out of the frame. -->
    <path d="M 60 0 H 140 L 131 114 H 69 Z" :fill="`url(#${uid}-blue)`" />
    <path d="M 86.5 0 H 113.5 L 110.4 114 H 89.6 Z" :fill="`url(#${uid}-white)`" />
    <path d="M 86.5 0 L 89.6 114 M 113.5 0 L 110.4 114" stroke="#081a4a" stroke-opacity="0.35" stroke-width="0.8" fill="none" />
    <path d="M 60 0 H 140 L 131 114 H 69 Z" :fill="`url(#${uid}-weave)`" />
    <path d="M 60 0 H 140 L 131 114 H 69 Z" :fill="`url(#${uid}-satin)`" />

    <!-- The ring and the bar the ribbon is folded through. -->
    <circle cx="100" cy="124" r="6.2" fill="none" :stroke="`url(#${uid}-gold-bar)`" stroke-width="3.4" />
    <rect x="63" y="104" width="74" height="14" rx="7" :fill="`url(#${uid}-gold-bar)`" />
    <path d="M 69 107 H 131" stroke="#fffbe6" stroke-opacity="0.75" stroke-width="1" stroke-linecap="round" />
    <path d="M 69 115.6 H 131" stroke="#3d2802" stroke-opacity="0.5" stroke-width="0.8" stroke-linecap="round" />

    <!-- Gunmetal brackets with chrome bolts. -->
    <g v-for="(bracket, i) in BRACKETS" :key="i">
      <rect
        :x="bracket.x - 6"
        :y="bracket.y - 9"
        width="12"
        height="18"
        rx="3"
        :fill="`url(#${uid}-steel)`"
        stroke="#0d1015"
        stroke-width="0.8"
        :transform="`rotate(${bracket.angle} ${bracket.x} ${bracket.y})`"
      />
      <g :transform="`translate(${bracket.bx} ${bracket.by})`">
        <polygon :points="HEX" :fill="`url(#${uid}-bolt)`" stroke="#2a3038" stroke-width="0.6" />
        <circle r="1.1" fill="#3a414d" opacity="0.7" />
      </g>
    </g>

    <!-- The plate: a bevelled rim round a brushed face. -->
    <path :d="outline" :fill="`url(#${uid}-rim)`" stroke="#2e1f02" stroke-opacity="0.65" stroke-width="1" />
    <path :d="face" :fill="`url(#${uid}-face)`" :filter="`url(#${uid}-brush)`" />
    <path :d="face" :fill="`url(#${uid}-glow)`" />
    <path :d="face" fill="none" :stroke="`url(#${uid}-bevel)`" stroke-width="1.6" />

    <!-- Engraving: a light lip under every groove, then the groove. -->
    <g class="medal__lip" transform="translate(0.9 1.1)" fill="#fff3bf" fill-opacity="0.7" stroke="#fff3bf" stroke-opacity="0.7">
      <path :d="border" fill="none" stroke-width="1.2" />
      <text x="100" y="161" text-anchor="middle" class="f4__label" stroke="none">BMRL · CHAMPION</text>
      <text x="38.5" y="216" class="f4__big" stroke="none">F4</text>
      <text x="150" y="250" text-anchor="end" class="f4__season" stroke="none">S2</text>
      <path d="M 49 224 H 73 V 230 A 12 12 0 0 1 49 230 Z M 59 241 H 63 V 248 H 59 Z M 53 248 H 69 V 253 H 53 Z" stroke="none" />
      <path d="M 49 227 C 41 227, 41 238, 51 238 M 73 227 C 81 227, 81 238, 71 238" fill="none" stroke-width="2" />
      <path d="M 146 203 C 141 196, 137 188, 135 176 M 146 203 C 151 196, 155 188, 157 176" fill="none" stroke-width="1.6" />
      <ellipse v-for="(leaf, i) in LEAVES" :key="`l${i}`" :cx="leaf[0]" :cy="leaf[1]" rx="2.3" ry="5" :transform="`rotate(${leaf[2]} ${leaf[0]} ${leaf[1]})`" stroke="none" />
    </g>
    <g :filter="`url(#${uid}-engrave)`" :fill="`url(#${uid}-groove)`" :stroke="`url(#${uid}-groove)`">
      <path :d="border" fill="none" stroke-width="1.2" />
      <text x="100" y="161" text-anchor="middle" class="f4__label" stroke="none">BMRL · CHAMPION</text>
      <text x="38.5" y="216" class="f4__big" stroke="none">F4</text>
      <text x="150" y="250" text-anchor="end" class="f4__season" stroke="none">S2</text>
      <path d="M 49 224 H 73 V 230 A 12 12 0 0 1 49 230 Z M 59 241 H 63 V 248 H 59 Z M 53 248 H 69 V 253 H 53 Z" stroke="none" />
      <path d="M 49 227 C 41 227, 41 238, 51 238 M 73 227 C 81 227, 81 238, 71 238" fill="none" stroke-width="2" />
      <path d="M 146 203 C 141 196, 137 188, 135 176 M 146 203 C 151 196, 155 188, 157 176" fill="none" stroke-width="1.6" />
      <ellipse v-for="(leaf, i) in LEAVES" :key="`g${i}`" :cx="leaf[0]" :cy="leaf[1]" rx="2.3" ry="5" :transform="`rotate(${leaf[2]} ${leaf[0]} ${leaf[1]})`" stroke="none" />
    </g>
    <!-- A spark of light on the upper bevel. -->
    <path d="M 62 133.2 H 92" stroke="#fffdf0" stroke-width="1.3" stroke-linecap="round" opacity="0.85" />
  </svg>

  <svg class="medal__sheen" viewBox="0 0 200 280" aria-hidden="true" focusable="false">
    <defs>
      <clipPath :id="`${uid}-clip`"><path :d="outline" /></clipPath>
      <linearGradient :id="`${uid}-sweep`" x1="0" y1="0" x2="1" y2="0">
        <stop offset="0" stop-color="#fff" stop-opacity="0" />
        <stop offset="0.5" stop-color="#fffdf2" stop-opacity="0.75" />
        <stop offset="1" stop-color="#fff" stop-opacity="0" />
      </linearGradient>
    </defs>
    <g :clip-path="`url(#${uid}-clip)`">
      <rect class="medal__sweep" x="-70" y="110" width="56" height="190" :fill="`url(#${uid}-sweep)`" />
    </g>
  </svg>
</template>

<style>
.f4__label {
  font-family: var(--font-mono);
  font-size: 7.6px;
  font-weight: 700;
  letter-spacing: 1.9px;
}

.f4__big {
  font-family: var(--font-display);
  font-size: 60px;
  font-weight: 800;
  letter-spacing: -1px;
}

.f4__season {
  font-family: var(--font-display);
  font-size: 30px;
  font-weight: 800;
}
</style>
