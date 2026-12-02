<script setup>
// A plush Santa hat for a round avatar, after the league's own winter logo:
// velvet red, lit from the upper right, its tip flopping over to the left
// with a deep fold where it bends; a thick fur band hugging the top of the
// head and a fluffy pompom hanging on the left. Fur edges are roughened with
// an SVG turbulence displacement, the velvet carries a faint weave; it
// casts a soft shadow on the avatar.
//
// Place it inside a positioned box around the avatar; it sizes and seats
// itself from the avatar's width (--hat-avatar, default 68px).
import { useId } from 'vue'

const id = useId()
// Tufts of fur along the band and over the pompom: [x, y, r, light].
const BAND_TUFTS = [
  [30, 90, 6.5, 1], [38, 84, 7, 0], [47, 80, 7.5, 1], [57, 77, 7, 0], [67, 75, 7.5, 1], [77, 74, 7, 0],
  [87, 74, 7.5, 1], [97, 75, 7, 0], [107, 77, 7.5, 1], [116, 81, 7, 0], [124, 86, 6.5, 1],
  [35, 94, 5.5, 0], [52, 87, 5.5, 1], [70, 83, 5.5, 0], [88, 83, 5.5, 1], [106, 85, 5.5, 0], [120, 90, 5, 1]
]
const POM_TUFTS = [[10, 69, 4.6, 1], [18, 67, 4.6, 0], [20, 75, 4.4, 1], [12, 79, 4.4, 0], [7, 76, 3.8, 1], [14, 73, 4.2, 1]]
</script>

<template>
  <svg class="santa" viewBox="0 0 140 120" aria-hidden="true" focusable="false">
    <defs>
      <linearGradient :id="`${id}-red`" x1="0.85" y1="0.1" x2="0.1" y2="0.85">
        <stop offset="0" stop-color="#ff5a55" />
        <stop offset="0.45" stop-color="#df2333" />
        <stop offset="1" stop-color="#8c0b1a" />
      </linearGradient>
      <radialGradient :id="`${id}-sheen`" cx="98" cy="40" r="32" gradientUnits="userSpaceOnUse">
        <stop offset="0" stop-color="#ffb1a8" stop-opacity="0.55" />
        <stop offset="1" stop-color="#ffb1a8" stop-opacity="0" />
      </radialGradient>
      <linearGradient :id="`${id}-fur`" x1="0" y1="0" x2="0" y2="1">
        <stop offset="0" stop-color="#ffffff" />
        <stop offset="0.6" stop-color="#f1f4f9" />
        <stop offset="1" stop-color="#c9d3e2" />
      </linearGradient>
      <radialGradient :id="`${id}-pom`" cx="0.38" cy="0.32" r="0.75">
        <stop offset="0" stop-color="#ffffff" />
        <stop offset="0.65" stop-color="#eef2f8" />
        <stop offset="1" stop-color="#c3cddd" />
      </radialGradient>
      <!-- Fur: the outline broken up by turbulence, so it reads as fibres. -->
      <filter :id="`${id}-fluff`" x="-15%" y="-25%" width="130%" height="150%">
        <feTurbulence type="fractalNoise" baseFrequency="0.9" numOctaves="3" seed="7" result="noise" />
        <feDisplacementMap in="SourceGraphic" in2="noise" scale="3.4" xChannelSelector="R" yChannelSelector="G" result="fibres" />
        <feGaussianBlur in="fibres" stdDeviation="0.3" />
      </filter>
      <!-- Velvet: a faint weave multiplied into the red. -->
      <filter :id="`${id}-velvet`" x="0" y="0" width="100%" height="100%">
        <feTurbulence type="fractalNoise" baseFrequency="1.6" numOctaves="2" seed="3" result="weave" />
        <feColorMatrix in="weave" type="matrix" values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 -0.9 0.62" result="dark" />
        <feComposite in="dark" in2="SourceGraphic" operator="in" result="texture" />
        <feMerge>
          <feMergeNode in="SourceGraphic" />
          <feMergeNode in="texture" />
        </feMerge>
      </filter>
      <filter :id="`${id}-soft`" x="-30%" y="-30%" width="160%" height="160%">
        <feGaussianBlur stdDeviation="2.2" />
      </filter>
      <filter :id="`${id}-crease`" x="-30%" y="-30%" width="160%" height="160%">
        <feGaussianBlur stdDeviation="1.6" />
      </filter>
    </defs>

    <!-- Shadow of the band on the head. -->
    <path class="santa__shadow" d="M 30 104 C 52 92, 80 88, 128 96 L 128 102 C 92 96, 56 98, 30 110 Z" :filter="`url(#${id}-soft)`" />

    <!-- The body of the hat, up from the band and over to the left. -->
    <g :filter="`url(#${id}-velvet)`">
      <path :fill="`url(#${id}-red)`" d="M 120 76 C 124 60, 116 42, 100 33 C 86 25, 68 21, 52 22 C 36 23, 22 30, 15 42 C 11 49, 9 57, 10 64 L 21 65 C 21 58, 23 51, 28 46 C 34 40, 44 38, 52 42 C 50 52, 47 63, 45 76 Z" />
    </g>
    <path :fill="`url(#${id}-sheen)`" d="M 120 76 C 124 60, 116 42, 100 33 C 86 25, 68 21, 52 22 C 64 32, 78 50, 82 76 Z" />
    <!-- The fold where the tip bends over: dark crease below, lit ridge above. -->
    <path class="santa__crease" d="M 27 47 C 34 40, 44 38, 52 42 C 50 52, 48 62, 47 70" :filter="`url(#${id}-crease)`" />
    <path class="santa__ridge" d="M 20 36 C 32 26, 48 22, 64 22 C 80 23, 94 28, 104 36" />
    <path class="santa__fold" d="M 66 32 C 71 44, 73 58, 73 72" :filter="`url(#${id}-crease)`" />

    <!-- Fur band. -->
    <g :filter="`url(#${id}-fluff)`">
      <path :fill="`url(#${id}-fur)`" d="M 26 92 C 24 84, 30 80, 37 79 C 56 70, 92 66, 120 72 C 129 73, 135 78, 133 86 C 132 93, 126 96, 119 95 C 94 89, 58 90, 38 99 C 30 102, 26 98, 26 92 Z" />
      <circle v-for="(tuft, i) in BAND_TUFTS" :key="i" :cx="tuft[0]" :cy="tuft[1]" :r="tuft[2]" :class="tuft[3] ? 'santa__tuft' : 'santa__tuft santa__tuft--shade'" />
    </g>

    <!-- Pompom. -->
    <g :filter="`url(#${id}-fluff)`">
      <circle cx="14" cy="73" r="10.5" :fill="`url(#${id}-pom)`" />
      <circle v-for="(tuft, i) in POM_TUFTS" :key="`p${i}`" :cx="tuft[0]" :cy="tuft[1]" :r="tuft[2]" :class="tuft[3] ? 'santa__tuft' : 'santa__tuft santa__tuft--shade'" />
    </g>
  </svg>
</template>

<style scoped>
/* Seated on the avatar: 100 hat units are the avatar's width, the avatar's
   centre is at (80, 112) in the hat's own drawing, tipped 10° to the left. */
.santa {
  --size: var(--hat-avatar, 68px);
  position: absolute;
  z-index: 2;
  left: calc(var(--size) * (0.5 - 0.8));
  top: calc(var(--size) * (0.5 - 1.12));
  width: calc(var(--size) * 1.4);
  max-width: none;
  height: calc(var(--size) * 1.2);
  overflow: visible;
  pointer-events: none;
  transform: rotate(-10deg);
  transform-origin: 57.14% 93.33%;
  filter: drop-shadow(0 2px 3px rgba(0, 0, 0, 0.4));
}

.santa__shadow {
  fill: rgba(0, 0, 0, 0.45);
}

.santa__crease {
  fill: none;
  stroke: #4e0510;
  stroke-width: 4.5;
  stroke-linecap: round;
  opacity: 0.6;
}

.santa__fold {
  fill: none;
  stroke: #5d0712;
  stroke-width: 3;
  stroke-linecap: round;
  opacity: 0.28;
}

.santa__ridge {
  fill: none;
  stroke: #ff9a92;
  stroke-width: 1.4;
  stroke-linecap: round;
  opacity: 0.55;
}

.santa__tuft {
  fill: #ffffff;
}

.santa__tuft--shade {
  fill: #e4e9f1;
}
</style>
