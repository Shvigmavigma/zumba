<script setup>
// The endurance winners' backdrop (see enduranceWinner.js): a night stage as a
// long exposure. Headlights and tail lights draw their lines up the climb
// behind the avatar, a car's light runs along the banner's now and then (not
// the small cards': every frame of it is a repaint), the title
// layers drift underneath and a large "4H" stands behind the avatar. Dark in
// both themes, with colours of its own: the site's blue turns red in winter.
// Decorative only; place it in a positioned, rounded card.
import { useId } from 'vue'
import SeasonTitleLayers from './SeasonTitleLayers.vue'

defineProps({
  /** 'hero' for the profile banner, 'card' for licences and podium cards. */
  size: { type: String, default: 'hero' },
  /** The avatar's centre (CSS lengths): the "4H" stands behind it. */
  cx: { type: String, default: '50%' },
  cy: { type: String, default: '50%' }
})

const uid = `night-${useId()}`
// One bend up the hill; every line is the same road a little further out.
const line = (offset, spread) =>
  `M -40 ${268 + offset} C 260 ${276 + offset}, 420 ${236 + offset * 0.9}, 600 ${176 + offset * 0.7} S 860 ${60 + spread}, 1240 ${18 + spread * 1.5}`
const HEADLIGHTS = [
  { d: line(-30, -26), w: 1.4, o: 0.5 },
  { d: line(-22, -16), w: 2.6, o: 0.85 },
  { d: line(-14, -9), w: 1, o: 0.45 }
]
const TAIL_LIGHTS = [
  { d: line(4, 12), w: 1.2, o: 0.55 },
  { d: line(12, 22), w: 2.8, o: 0.9 },
  { d: line(22, 36), w: 1.4, o: 0.5 }
]
</script>

<template>
  <div class="night" :class="`night--${size}`" :style="{ '--cx': cx, '--cy': cy }" aria-hidden="true">
    <SeasonTitleLayers :size="size" title="endurance" />
    <svg class="night__road" viewBox="0 0 1200 300" preserveAspectRatio="xMaxYMid slice" focusable="false">
      <defs>
        <linearGradient :id="`${uid}-white`" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="1200" y2="0">
          <stop offset="0" stop-color="#cfe3ff" stop-opacity="0.15" />
          <stop offset="0.55" stop-color="#e6f0ff" stop-opacity="0.6" />
          <stop offset="1" stop-color="#ffffff" />
        </linearGradient>
        <linearGradient :id="`${uid}-red`" gradientUnits="userSpaceOnUse" x1="0" y1="0" x2="1200" y2="0">
          <stop offset="0" stop-color="#ff2b2b" stop-opacity="0.2" />
          <stop offset="0.6" stop-color="#ff3a30" stop-opacity="0.75" />
          <stop offset="1" stop-color="#ff6a4d" />
        </linearGradient>
      </defs>
      <g fill="none" stroke-linecap="round">
        <g v-for="(group, index) in [HEADLIGHTS, TAIL_LIGHTS]" :key="index" :stroke="`url(#${uid}-${index ? 'red' : 'white'})`">
          <!-- The glow is a wide, faint stroke: a blur filter would be repainted with every frame. -->
          <path :d="group[1].d" stroke-width="34" opacity="0.07" />
          <path :d="group[1].d" stroke-width="14" opacity="0.13" />
          <path v-for="(trail, i) in group" :key="i" :d="trail.d" :stroke-width="trail.w" :opacity="trail.o" />
        </g>
        <template v-if="size === 'hero'">
          <path class="night__car night__car--up" :d="TAIL_LIGHTS[1].d" pathLength="100" stroke="#ffb3a6" stroke-width="4" />
          <path class="night__car night__car--down" :d="HEADLIGHTS[1].d" pathLength="100" stroke="#ffffff" stroke-width="4" />
        </template>
      </g>
    </svg>
    <span class="night__hours"><b>4H</b></span>
    <span class="night__rim season-rim season-rim--endurance"></span>
  </div>
</template>

<style scoped>
.night {
  --hours-size: clamp(120px, 12vw, 160px);
  /* Where the card's text sits: the lights are dimmed there so it stays easy to read. */
  --shade-x: 36%;
  position: absolute;
  inset: 0;
  overflow: hidden;
  /* Keeps the plate's own dark surface behind the blended title layers. */
  isolation: isolate;
  border-radius: inherit;
  background:
    radial-gradient(46% 95% at var(--cx) var(--cy), rgba(111, 177, 255, 0.24), transparent 70%),
    radial-gradient(60% 90% at 100% 0%, rgba(255, 58, 48, 0.16), transparent 70%),
    linear-gradient(135deg, #0b1a38 0%, #050b1a 55%, #0a0d1c 100%);
  pointer-events: none;
}

.night--card {
  --hours-size: 76px;
  --shade-x: 50%;
}

.night__road {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
}

.night--card .night__road {
  opacity: 0.7;
}

/* A car passes: a short stretch of brighter light runs the whole line, then
   the road is empty for a while. */
.night__car {
  opacity: 0.9;
  stroke-dasharray: 7 200;
  stroke-dashoffset: 8;
}

.night__car--up {
  animation: night-up 7s cubic-bezier(0.4, 0, 0.7, 1) infinite;
}

.night__car--down {
  animation: night-down 9s cubic-bezier(0.3, 0, 0.6, 1) 2.5s infinite;
}

@keyframes night-up {
  0% { stroke-dashoffset: 8; }
  30%, 100% { stroke-dashoffset: -101; }
}

@keyframes night-down {
  0% { stroke-dashoffset: -101; }
  26%, 100% { stroke-dashoffset: 8; }
}

/* A soft shadow over the lights behind the card's text. */
.night::after {
  position: absolute;
  inset: 0;
  background: radial-gradient(48% 120% at var(--shade-x) 50%, rgba(4, 9, 22, 0.72), transparent 78%);
  content: '';
}

/* ---------- The 4H behind the avatar ---------- */
.night__hours {
  position: absolute;
  top: var(--cy);
  left: var(--cx);
  z-index: 1;
  font-family: var(--font-display);
  font-size: var(--hours-size);
  font-weight: 900;
  line-height: 1;
  letter-spacing: -0.05em;
  white-space: nowrap;
  transform: translate(-50%, -52%) rotate(-8deg);
}

.night__hours b {
  display: block;
  background: linear-gradient(100deg, #ffffff 8%, #a9d2ff 42%, #4d8ef0 58%, #ff4a3d 92%);
  -webkit-background-clip: text;
  background-clip: text;
  color: transparent;
  filter: drop-shadow(0 0 22px rgba(111, 177, 255, 0.45));
  opacity: 0.45;
  animation: night-breathe 4.5s ease-in-out infinite alternate;
}

@keyframes night-breathe {
  from { opacity: 0.36; }
  to { opacity: 0.58; }
}

/* Above the shade (the rim itself is .season-rim in ranks.css). */
.night__rim {
  z-index: 1;
}

/* On a phone the banner is a tall column: the road stays at the top, beside the avatar. */
@media (max-width: 600px) {
  .night--hero .night__road {
    height: 170px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .night__car,
  .night__hours b {
    animation: none;
  }
}
</style>
