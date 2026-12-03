<script setup>
// A medal given as a picture rather than drawn in SVG: the image, with a
// transparent background, standing full height in the middle of its box,
// and the same band of light as the drawn medals on a layer of its own
// (MedalArt.vue plays it). The band is masked by the picture itself, so it
// crosses only the medal, and starts where the medal's body does: the
// ribbon above gets none.
import { computed, useId } from 'vue'

const props = defineProps({
  src: { type: String, required: true },
  /** Width over height of the medal's box (MEDAL_BOXES). */
  ratio: { type: Number, required: true },
  /** Where the medal's body starts, as a share of the height. */
  body: { type: Number, default: 0 }
})

const uid = `picture-${useId()}`
const height = computed(() => 200 / props.ratio)
const mask = computed(() => `url("${props.src}") center / contain no-repeat`)
</script>

<template>
  <img class="medal__art" :src="src" alt="" draggable="false" decoding="async" />
  <svg
    class="medal__sheen"
    :viewBox="`0 0 200 ${height}`"
    :style="{ mask, WebkitMask: mask }"
    aria-hidden="true"
    focusable="false"
  >
    <defs>
      <linearGradient :id="`${uid}-sweep`" x1="0" y1="0" x2="1" y2="0">
        <stop offset="0" stop-color="#fff" stop-opacity="0" />
        <stop offset="0.5" stop-color="#ffffff" stop-opacity="0.55" />
        <stop offset="1" stop-color="#fff" stop-opacity="0" />
      </linearGradient>
    </defs>
    <rect class="medal__sweep" x="-70" :y="height * body" width="56" :height="height * (1 - body)" :fill="`url(#${uid}-sweep)`" />
  </svg>
</template>
