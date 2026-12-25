<script setup>
// The pilot's medals, where the per-simulator RER cards used to be (the
// licences below carry the same numbers): just the medals, no case, no
// captions. Each hangs by its ribbon, which fades out upwards (a looped
// ribbon ends in its loop and shows whole); the medals stand on one line at
// the bottom, so their bodies line up whatever their ribbons. They drop into
// place once when the profile opens, and a medal swings when the pointer
// comes to it (MedalArt). With none yet, a faint outline of a medal stands
// there.
//
// The name and the day a medal was awarded show in a small note on hover,
// keyboard focus or a tap (HoverNote: it lives on <body>, so the hero that
// clips what sticks out of it never cuts it).
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import MedalArt from '../../medals/MedalArt.vue'
import { MEDAL_BOXES, MEDALS, medalName } from '../../medals/catalog'
import { formatShortDate } from '../../timezone'
import HoverNote from '../../ui/HoverNote.vue'

const props = defineProps({
  medals: { type: Array, default: () => [] },
  own: { type: Boolean, default: false }
})

const { t } = useI18n()
// Only medals this build knows how to draw.
const shown = computed(() => props.medals
  .filter((item) => MEDALS[item.medal])
  .map((item) => ({
    ...item,
    name: medalName(t, item.medal),
    date: t('medals.shelf.awarded', { date: formatShortDate(item.awarded_at) })
  })))
const emptyHint = computed(() => (props.own ? t('medals.shelf.emptyOwn') : t('medals.shelf.emptyHint')))
</script>

<template>
  <ul v-if="shown.length" class="medals" :aria-label="t('medals.shelf.title')">
    <HoverNote
      v-for="(item, index) in shown"
      :key="item.id"
      tag="li"
      class="medals__item medal-host"
      :style="{ '--i': index }"
      :title="item.name"
      :text="item.date"
    >
      <span class="medals__hang" :class="{ 'medals__hang--loop': MEDAL_BOXES[item.medal]?.loop }">
        <MedalArt :code="item.medal" :size="118" :label="`${item.name}. ${item.date}`" tabindex="0" />
      </span>
    </HoverNote>
  </ul>

  <div v-else class="medals medals--empty">
    <HoverNote class="medals__item" :title="t('medals.shelf.emptyTitle')" :text="emptyHint">
      <svg class="medals__ghost" viewBox="0 0 40 56" role="img" :aria-label="`${t('medals.shelf.emptyTitle')}. ${emptyHint}`" tabindex="0">
        <path d="M 12 2 H 28 L 25 22 H 15 Z" />
        <circle cx="20" cy="37" r="14" />
        <circle cx="20" cy="37" r="9" stroke-dasharray="2.2 2.6" />
      </svg>
    </HoverNote>
  </div>
</template>

<style scoped>
.medals {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  justify-content: center;
  gap: 4px 10px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.medals__item {
  position: relative;
  display: block;
  border-radius: var(--r-sm);
}

/* The ribbon fades out upwards instead of ending in a cut. The drop into
   place lives on this wrapper, so the hover swing on the medal never
   restarts it. */
.medals__hang {
  display: block;
  -webkit-mask-image: linear-gradient(180deg, transparent 0, #000 26%);
  mask-image: linear-gradient(180deg, transparent 0, #000 26%);
  transform-origin: 50% 0;
  animation: medals-drop 1.1s var(--ease-out) both;
  animation-delay: calc(var(--i, 0) * 140ms + 150ms);
}

.medals__hang--loop {
  -webkit-mask-image: none;
  mask-image: none;
}

@keyframes medals-drop {
  0% { opacity: 0; transform: translateY(-16px) rotate(-5deg); }
  45% { opacity: 1; transform: translateY(0) rotate(3deg); }
  70% { transform: rotate(-1.4deg); }
  100% { opacity: 1; transform: none; }
}

.medals__item :deep(.medal) {
  outline: none;
  cursor: default;
}

.medals__item:has(:focus-visible) {
  outline: 2px solid var(--bm-blue-bright);
  outline-offset: 4px;
}

/* No medals yet: a faint outline where they will hang. */
.medals__ghost {
  display: block;
  width: 52px;
  height: 72px;
  fill: none;
  stroke: var(--c-text-3);
  stroke-width: 1.3;
  stroke-linejoin: round;
  opacity: 0.55;
  outline: none;
  transition: opacity var(--dur-2);
}

.medals__item:hover .medals__ghost,
.medals__item:focus-within .medals__ghost {
  opacity: 0.9;
}

@media (prefers-reduced-motion: reduce) {
  .medals__hang {
    animation: none;
  }
}
</style>
