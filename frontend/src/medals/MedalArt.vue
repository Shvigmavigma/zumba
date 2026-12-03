<script setup>
// One medal at any width (its artwork in src/medals: a picture keeps its
// own proportions, MEDAL_BOXES; a drawn one would be 200 × 280). It hangs
// from the top of its ribbon: when the pointer comes to it, or to the item
// that holds it (marked .medal-host), it swings there once and a band of
// light crosses the metal, on a layer of its own so the artwork is never
// redrawn. Both play to the end even if the pointer leaves early; with
// reduced motion the medal stays still.
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import { reducedMotion } from '../ui/motion/env'
import { MEDAL_BOXES, MEDALS } from './catalog'

const props = defineProps({
  code: { type: String, required: true },
  /** Width in px; the height follows from the medal's box. */
  size: { type: Number, default: 96 },
  /** Accessible name; without it the medal is decorative. */
  label: { type: String, default: '' }
})

const art = computed(() => MEDALS[props.code] || null)
const box = computed(() => {
  const own = MEDAL_BOXES[props.code]
  return own ? { '--medal-w': `${props.size}px`, aspectRatio: String(own.ratio) } : { '--medal-w': `${props.size}px` }
})
const root = ref(null)
let host = null
let swing = null

const SWING = [
  { transform: 'rotate(0deg)' },
  { transform: 'rotate(4.5deg)', offset: 0.18 },
  { transform: 'rotate(-3deg)', offset: 0.4 },
  { transform: 'rotate(1.6deg)', offset: 0.62 },
  { transform: 'rotate(-0.6deg)', offset: 0.82 },
  { transform: 'rotate(0deg)' }
]
const SWEEP = [
  { transform: 'translateX(0) skewX(-16deg)' },
  { transform: 'translateX(340px) skewX(-16deg)' }
]
const EASE = 'cubic-bezier(0.22, 1, 0.36, 1)'

function play() {
  const el = root.value
  if (!el || reducedMotion.value || typeof el.animate !== 'function') return
  if (swing && swing.playState === 'running') return
  swing = el.animate(SWING, { duration: 1700, easing: EASE })
  el.querySelector('.medal__sweep')?.animate(SWEEP, { duration: 1150, easing: EASE })
}

onMounted(() => {
  host = root.value?.closest('.medal-host') || root.value
  host?.addEventListener('pointerenter', play)
})

onBeforeUnmount(() => host?.removeEventListener('pointerenter', play))
</script>

<template>
  <span
    ref="root"
    class="medal"
    :style="box"
    :role="label ? 'img' : undefined"
    :aria-label="label || undefined"
    :aria-hidden="label ? undefined : 'true'"
  >
    <component :is="art" v-if="art" />
  </span>
</template>

<style>
.medal {
  position: relative;
  display: inline-block;
  flex: none;
  width: var(--medal-w);
  aspect-ratio: 200 / 280;
  transform-origin: 50% 0;
}

.medal > svg,
.medal > img {
  position: absolute;
  inset: 0;
  width: 100%;
  max-width: none;
  height: 100%;
  overflow: visible;
}

.medal > img {
  object-fit: contain;
  -webkit-user-drag: none;
  user-select: none;
}

.medal__art {
  filter: drop-shadow(0 7px 9px rgba(0, 0, 0, 0.42)) drop-shadow(0 1px 1px rgba(0, 0, 0, 0.3));
}

.medal__sweep {
  transform: skewX(-16deg);
  transform-box: fill-box;
  transform-origin: center;
}
</style>
