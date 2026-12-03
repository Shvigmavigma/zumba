<script setup>
// NASCAR champion: a round medal in two metals. A chrome rim with a reeded
// edge like a coin, NASCAR and CHAMPION engraved round it between two stars;
// a gold centre turned on a lathe (fine rings), with a tri-oval speedway laid
// in black enamel inside gold walls: a dashed lane, a chequered start line on
// the dogleg, and a raised number 1 in the infield under three stars. It hangs
// from a chequered ribbon with red edges.
//
// Two layers (MedalArt.vue stacks them): the still artwork, and a light
// sweep of its own on top, so a hover never redraws the metal.
import { useId } from 'vue'
import { reededEdge, starPath } from './shapes'

const uid = `nascar-${useId()}`
const CX = 100
const CY = 198
const R = 78
const reeds = reededEdge(CX, CY, 74.8, 77.4, 120)
const TURNED = Array.from({ length: 20 }, (_, i) => 6 + i * 2.9)
const topArc = `M ${CX - 65.6} ${CY} A 65.6 65.6 0 0 1 ${CX + 65.6} ${CY}`
const bottomArc = `M ${CX - 71.2} ${CY} A 71.2 71.2 0 0 0 ${CX + 71.2} ${CY}`
const rimStars = [starPath(CX - 68.4, CY, 3.6), starPath(CX + 68.4, CY, 3.6)]
const fieldStars = [starPath(86, 155, 4.6), starPath(100, 152, 5.4), starPath(114, 155, 4.6)]

const OUTER = 'M 100 170 C 129 170, 152 177, 152 198 C 152 213, 142 223, 126 227 L 100 235 L 74 227 C 58 223, 48 213, 48 198 C 48 177, 71 170, 100 170 Z'
const INNER = 'M 100 181 C 122 181, 140 186, 140 198 C 140 208, 133 215, 121 218 L 100 224 L 79 218 C 67 215, 60 208, 60 198 C 60 186, 78 181, 100 181 Z'
const LANE = 'M 100 175.5 C 125.5 175.5, 146 181.5, 146 198 C 146 210.5, 137.5 219, 123.5 222.5 L 100 229.5 L 76.5 222.5 C 62.5 219, 54 210.5, 54 198 C 54 181.5, 74.5 175.5, 100 175.5 Z'
</script>

<template>
  <svg class="medal__art" viewBox="0 0 200 280" aria-hidden="true" focusable="false">
    <defs>
      <linearGradient :id="`${uid}-cloth`" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#0b0c0f" />
        <stop offset="0.45" stop-color="#23262d" />
        <stop offset="1" stop-color="#14161a" />
      </linearGradient>
      <linearGradient :id="`${uid}-red`" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#8c0c16" />
        <stop offset="0.45" stop-color="#e0202f" />
        <stop offset="1" stop-color="#a8101d" />
      </linearGradient>
      <pattern :id="`${uid}-checks`" width="10" height="10" patternUnits="userSpaceOnUse" x="90" y="0">
        <rect width="10" height="10" fill="#eef1f6" />
        <rect width="5" height="5" fill="#111317" />
        <rect x="5" y="5" width="5" height="5" fill="#111317" />
      </pattern>
      <linearGradient :id="`${uid}-satin`" x1="0" y1="0" x2="1" y2="0">
        <stop offset="0" stop-color="#000" stop-opacity="0.45" />
        <stop offset="0.2" stop-color="#000" stop-opacity="0" />
        <stop offset="0.44" stop-color="#fff" stop-opacity="0.16" />
        <stop offset="0.6" stop-color="#fff" stop-opacity="0" />
        <stop offset="1" stop-color="#000" stop-opacity="0.45" />
      </linearGradient>
      <linearGradient :id="`${uid}-fade`" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#000" stop-opacity="0.35" />
        <stop offset="0.3" stop-color="#000" stop-opacity="0" />
      </linearGradient>
      <linearGradient :id="`${uid}-chrome-bar`" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#ffffff" />
        <stop offset="0.45" stop-color="#aab4c3" />
        <stop offset="1" stop-color="#4b5565" />
      </linearGradient>
      <linearGradient :id="`${uid}-chrome`" x1="0" y1="0" x2="1" y2="1">
        <stop offset="0" stop-color="#ffffff" />
        <stop offset="0.18" stop-color="#dfe6ee" />
        <stop offset="0.45" stop-color="#8b96a8" />
        <stop offset="0.62" stop-color="#eef2f7" />
        <stop offset="0.82" stop-color="#9aa5b6" />
        <stop offset="1" stop-color="#4b5565" />
      </linearGradient>
      <radialGradient :id="`${uid}-gold`" cx="0.38" cy="0.3" r="0.85">
        <stop offset="0" stop-color="#fff2b4" />
        <stop offset="0.38" stop-color="#ebbb34" />
        <stop offset="0.75" stop-color="#b07c10" />
        <stop offset="1" stop-color="#7a5406" />
      </radialGradient>
      <linearGradient :id="`${uid}-relief`" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#fff6cf" />
        <stop offset="1" stop-color="#e2aa12" />
      </linearGradient>
      <linearGradient :id="`${uid}-enamel`" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#3a404b" />
        <stop offset="0.5" stop-color="#1b1e24" />
        <stop offset="1" stop-color="#0d0f12" />
      </linearGradient>
      <linearGradient :id="`${uid}-gloss`" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#fff" stop-opacity="0.34" />
        <stop offset="0.45" stop-color="#fff" stop-opacity="0" />
      </linearGradient>
      <pattern :id="`${uid}-flag`" width="4" height="4" patternUnits="userSpaceOnUse" x="97" y="223">
        <rect width="4" height="4" fill="#f4f6fa" />
        <rect width="2" height="2" fill="#0d0f12" />
        <rect x="2" y="2" width="2" height="2" fill="#0d0f12" />
      </pattern>
      <!-- Engraving on chrome and gold: the groove's upper-left wall in shadow. -->
      <filter :id="`${uid}-engrave`" x="-10%" y="-10%" width="120%" height="120%" color-interpolation-filters="sRGB">
        <feOffset in="SourceAlpha" dx="0.8" dy="1" result="shift" />
        <feComposite in="SourceAlpha" in2="shift" operator="out" result="wall" />
        <feGaussianBlur in="wall" stdDeviation="0.35" result="soft" />
        <feFlood flood-color="#0b0d10" flood-opacity="0.85" />
        <feComposite in2="soft" operator="in" result="shade" />
        <feMerge>
          <feMergeNode in="SourceGraphic" />
          <feMergeNode in="shade" />
        </feMerge>
      </filter>
      <filter :id="`${uid}-cast`" x="-20%" y="-20%" width="140%" height="140%">
        <feGaussianBlur stdDeviation="0.9" />
      </filter>
    </defs>

    <!-- Chequered ribbon with red edges. -->
    <path d="M 60 0 H 140 L 131 112 H 69 Z" :fill="`url(#${uid}-cloth)`" />
    <rect x="85.5" y="0" width="3.6" height="112" :fill="`url(#${uid}-red)`" />
    <rect x="110.9" y="0" width="3.6" height="112" :fill="`url(#${uid}-red)`" />
    <rect x="90" y="0" width="20" height="112" :fill="`url(#${uid}-checks)`" />
    <path d="M 60 0 H 140 L 131 112 H 69 Z" :fill="`url(#${uid}-satin)`" />
    <path d="M 60 0 H 140 L 131 112 H 69 Z" :fill="`url(#${uid}-fade)`" />

    <!-- The ring and the chrome bar. -->
    <circle cx="100" cy="117" r="5.6" fill="none" :stroke="`url(#${uid}-chrome-bar)`" stroke-width="3.2" />
    <rect x="63" y="100" width="74" height="14" rx="7" :fill="`url(#${uid}-chrome-bar)`" />
    <path d="M 69 103 H 131" stroke="#fff" stroke-opacity="0.85" stroke-width="1" stroke-linecap="round" />
    <path d="M 69 111.6 H 131" stroke="#1f242c" stroke-opacity="0.45" stroke-width="0.8" stroke-linecap="round" />

    <!-- Chrome rim with a reeded edge. -->
    <circle :cx="CX" :cy="CY" :r="R" :fill="`url(#${uid}-chrome)`" stroke="#262c35" stroke-opacity="0.7" stroke-width="1" />
    <path :d="reeds" stroke="#1c2129" stroke-opacity="0.42" stroke-width="0.9" />
    <circle :cx="CX" :cy="CY" r="74.6" fill="none" stroke="#fff" stroke-opacity="0.55" stroke-width="0.7" />
    <circle :cx="CX" :cy="CY" r="74" fill="#0b0d10" fill-opacity="0.08" />

    <!-- Rim lettering and stars, engraved. -->
    <defs>
      <path :id="`${uid}-top`" :d="topArc" />
      <path :id="`${uid}-bottom`" :d="bottomArc" />
    </defs>
    <g transform="translate(0.6 0.8)" fill="#ffffff" fill-opacity="0.7">
      <text class="nascar__rim"><textPath :href="`#${uid}-top`" startOffset="50%" text-anchor="middle">NASCAR</textPath></text>
      <text class="nascar__rim"><textPath :href="`#${uid}-bottom`" startOffset="50%" text-anchor="middle">CHAMPION</textPath></text>
      <path v-for="(star, i) in rimStars" :key="`hs${i}`" :d="star" />
    </g>
    <g :filter="`url(#${uid}-engrave)`" fill="#3b4452">
      <text class="nascar__rim"><textPath :href="`#${uid}-top`" startOffset="50%" text-anchor="middle">NASCAR</textPath></text>
      <text class="nascar__rim"><textPath :href="`#${uid}-bottom`" startOffset="50%" text-anchor="middle">CHAMPION</textPath></text>
      <path v-for="(star, i) in rimStars" :key="`s${i}`" :d="star" />
    </g>

    <!-- Gold centre, lathe-turned. -->
    <circle :cx="CX" :cy="CY" r="63" fill="#1c1205" fill-opacity="0.55" />
    <circle :cx="CX" :cy="CY" r="62" :fill="`url(#${uid}-gold)`" />
    <circle v-for="ring in TURNED" :key="ring" :cx="CX" :cy="CY" :r="ring" fill="none" stroke="#5a3d05" stroke-opacity="0.09" stroke-width="0.8" />
    <path :d="`M ${CX - 62} ${CY} A 62 62 0 0 1 ${CX + 62} ${CY}`" fill="none" stroke="#3d2802" stroke-opacity="0.5" stroke-width="1.4" />
    <path :d="`M ${CX - 61.4} ${CY + 2} A 61.4 61.4 0 0 0 ${CX + 61.4} ${CY + 2}`" fill="none" stroke="#fff6cf" stroke-opacity="0.55" stroke-width="1" />

    <!-- The speedway: enamel inside gold walls. -->
    <path :d="`${OUTER} ${INNER}`" fill-rule="evenodd" fill="#2b1c03" opacity="0.6" transform="translate(0.8 1.2)" :filter="`url(#${uid}-cast)`" />
    <path :d="`${OUTER} ${INNER}`" fill-rule="evenodd" :fill="`url(#${uid}-enamel)`" />
    <path :d="`${OUTER} ${INNER}`" fill-rule="evenodd" :fill="`url(#${uid}-gloss)`" />
    <path :d="LANE" fill="none" stroke="#e8edf3" stroke-opacity="0.75" stroke-width="0.8" stroke-dasharray="3.2 2.6" />
    <rect x="97" y="223" width="6" height="13" :fill="`url(#${uid}-flag)`" />
    <path :d="OUTER" fill="none" stroke="#f7dc84" stroke-width="1.2" />
    <path :d="INNER" fill="none" stroke="#f7dc84" stroke-width="1.1" />

    <!-- Raised number one and three stars: cast shadow, lit edge, face. -->
    <g fill="#3d2802" opacity="0.65" :filter="`url(#${uid}-cast)`">
      <text class="nascar__number" transform="translate(101.4 215.4) skewX(-12)" text-anchor="middle">1</text>
      <path v-for="(star, i) in fieldStars" :key="`sd${i}`" :d="star" transform="translate(1 1.3)" />
    </g>
    <g fill="#fffbe6" opacity="0.8">
      <text class="nascar__number" transform="translate(99.4 213.2) skewX(-12)" text-anchor="middle">1</text>
      <path v-for="(star, i) in fieldStars" :key="`sh${i}`" :d="star" transform="translate(-0.5 -0.6)" />
    </g>
    <g :fill="`url(#${uid}-relief)`">
      <text class="nascar__number" transform="translate(100 213.8) skewX(-12)" text-anchor="middle">1</text>
      <path v-for="(star, i) in fieldStars" :key="`sf${i}`" :d="star" />
    </g>

    <!-- League mark under the track. -->
    <text x="100.6" y="254.8" text-anchor="middle" class="nascar__mark" fill="#fff6cf" fill-opacity="0.6">BMRL</text>
    <text x="100" y="254" text-anchor="middle" class="nascar__mark" fill="#5a3d05" :filter="`url(#${uid}-engrave)`">BMRL</text>
  </svg>

  <svg class="medal__sheen" viewBox="0 0 200 280" aria-hidden="true" focusable="false">
    <defs>
      <clipPath :id="`${uid}-clip`"><circle :cx="CX" :cy="CY" :r="R" /></clipPath>
      <linearGradient :id="`${uid}-sweep`" x1="0" y1="0" x2="1" y2="0">
        <stop offset="0" stop-color="#fff" stop-opacity="0" />
        <stop offset="0.5" stop-color="#ffffff" stop-opacity="0.75" />
        <stop offset="1" stop-color="#fff" stop-opacity="0" />
      </linearGradient>
    </defs>
    <g :clip-path="`url(#${uid}-clip)`">
      <rect class="medal__sweep" x="-70" y="110" width="56" height="190" :fill="`url(#${uid}-sweep)`" />
    </g>
  </svg>
</template>

<style>
.nascar__rim {
  font-family: var(--font-mono);
  font-size: 9px;
  font-weight: 800;
  letter-spacing: 3.2px;
}

.nascar__number {
  font-family: var(--font-display);
  font-size: 35px;
  font-weight: 800;
}

.nascar__mark {
  font-family: var(--font-mono);
  font-size: 7px;
  font-weight: 700;
  letter-spacing: 2.4px;
}
</style>
