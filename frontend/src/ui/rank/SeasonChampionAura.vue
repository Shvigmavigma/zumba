<script setup>
// The season champion's finish for rows and cards in lists. RankAura renders
// it for the 'season' finish, so it is laid over its host the same way (the
// host must be position: relative): the drifting title layers and a gold rim.
// The dark plate itself comes from the 'season' surface in ranks.css.
// The endurance winners' finish ('endurance') is the same with their own title
// and light trails along the edges. Decorative only.
import SeasonTitleLayers from './SeasonTitleLayers.vue'

defineProps({
  /** 'lg' for big cards; rows and small cards use the default. */
  size: { type: String, default: 'md' },
  /** Whose title: 'season' or 'endurance'. */
  title: { type: String, default: 'season' }
})
</script>

<template>
  <span class="season-aura" :class="`season-aura--${title}`" aria-hidden="true">
    <SeasonTitleLayers :size="size === 'lg' ? 'card' : 'row'" :title="title" />
    <template v-if="title === 'endurance'">
      <span class="season-aura__trail"></span>
      <span class="season-aura__trail season-aura__trail--red"></span>
    </template>
    <span class="season-rim" :class="`season-rim--${title}`"></span>
  </span>
</template>

<style scoped>
/* It lies over the host's content, so the whole overlay is blended: the
   letters only ever add a little light, and what they hide stays readable. */
.season-aura {
  position: absolute;
  inset: 0;
  z-index: 2;
  overflow: hidden;
  /* Off screen the browser skips what is inside, so its endless animations cost nothing there. */
  content-visibility: auto;
  /* Hosts that cannot pass a radius by inheritance (table rows) set the variable. */
  border-radius: var(--aura-radius, inherit);
  box-shadow: inset 0 0 26px -10px rgba(245, 200, 76, 0.55);
  mix-blend-mode: screen;
  pointer-events: none;
}

.season-aura--endurance {
  box-shadow: inset 0 0 26px -10px rgba(111, 177, 255, 0.6);
}

/* Headlights along the top edge, tail lights along the bottom one: clear of
   the row's text. A strip as wide as the row crosses it and rests outside. */
.season-aura__trail {
  position: absolute;
  top: 3px;
  right: 0;
  left: 0;
  height: 2px;
  background: linear-gradient(90deg, #fff, rgba(169, 210, 255, 0.7) 12%, transparent 45%);
  transform: translateX(100%);
  animation: aura-headlights 8s cubic-bezier(0.4, 0, 0.6, 1) infinite;
}

.season-aura__trail--red {
  top: auto;
  bottom: 3px;
  background: linear-gradient(270deg, #ff8a78, rgba(255, 58, 48, 0.8) 12%, transparent 45%);
  transform: translateX(-100%);
  animation: aura-tail-lights 8s cubic-bezier(0.4, 0, 0.6, 1) 3.5s infinite;
}

@keyframes aura-headlights {
  0% { transform: translateX(100%); }
  30%, 100% { transform: translateX(-100%); }
}

@keyframes aura-tail-lights {
  0% { transform: translateX(-100%); }
  30%, 100% { transform: translateX(100%); }
}

@media (prefers-reduced-motion: reduce) {
  .season-aura__trail {
    animation: none;
  }
}
</style>
