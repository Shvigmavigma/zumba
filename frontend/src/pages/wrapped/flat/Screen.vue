<script setup>
import { computed } from 'vue'
import { BLUE, WHITE } from './looks'

// Draws its content once on the ground and once more inside every stripe, in the
// stripe's colours. Copies stay registered with the original and are inert.
const props = defineProps({ scene: { type: Object, required: true } })
const logo = bg => bg === WHITE ? 'light' : bg === BLUE ? 'mono' : 'dark'
const cuts = computed(() => props.scene.cuts.map((cut, i) => ({ ...cut, i, plain: cut.fg === props.scene.ground.fg })))
const place = cut => ({ ...paint(cut), '--at': cut.at, '--wide': cut.wide, '--i': cut.i })
const paint = layer => ({ '--bg': layer.bg, '--fg': layer.fg })
</script>

<template>
  <div class="ground" :style="paint(scene.ground)"></div>
  <!-- Text of one colour on both sides needs no copy: the stripe lies under it, without a seam. -->
  <div v-for="cut in cuts.filter(cut => cut.plain)" :key="cut.i" class="cut plain" aria-hidden="true" :style="place(cut)"></div>
  <div class="layer" :style="paint(scene.ground)"><slot :logo="logo(scene.ground.bg)" /></div>
  <div v-for="cut in cuts.filter(cut => !cut.plain)" :key="cut.i" class="cut" aria-hidden="true" inert :style="place(cut)">
    <div class="layer"><slot :logo="logo(cut.bg)" /></div>
  </div>
</template>

<style scoped>
.ground, .layer { position: absolute; inset: 0; color: var(--fg); }
.ground, .plain, .cut > .layer { background: var(--bg); }
.cut {
  --left: calc(var(--at) * 1cqw); --width: calc(var(--wide) * 1cqw);
  position: absolute; inset-block: 0; left: var(--left); width: var(--width); overflow: hidden;
  transform: skewX(-25deg); z-index: 1; pointer-events: none;
  will-change: transform;
}
.plain { z-index: 0; }
/* The copy moves against its window, so only the edge of the stripe travels. */
.cut > .layer {
  inset-inline: auto; left: calc(var(--left) * -1); width: 100cqw;
  transform-origin: calc(var(--left) + var(--width) / 2) 50%; transform: skewX(25deg);
}
.cut :deep(.poster) { visibility: hidden; }
.motion .cut, .motion .cut > .layer {
  animation: cut 1.05s calc(var(--late) + var(--i) * .1s) cubic-bezier(.2,.75,.2,1) backwards,
    sway 4.5s calc(1.6s + var(--i) * .5s) ease-in-out infinite alternate;
}
.motion .cut > .layer { animation-name: uncut, unsway; }
@keyframes cut { from { transform: translateX(130cqw) skewX(-25deg); } to { transform: translateX(0) skewX(-25deg); } }
@keyframes uncut { from { transform: skewX(25deg) translateX(-130cqw); } to { transform: skewX(25deg) translateX(0); } }
@keyframes sway { from { transform: translateX(0) skewX(-25deg); } to { transform: translateX(1.8cqw) skewX(-25deg); } }
@keyframes unsway { from { transform: skewX(25deg) translateX(0); } to { transform: skewX(25deg) translateX(-1.8cqw); } }
</style>
