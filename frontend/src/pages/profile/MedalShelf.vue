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
// keyboard focus or a tap. The note lives on <body>, not in the hero (the
// hero clips what sticks out of it), under the medal when there is room in
// the window and above it when there is not, always inside the window.
import { computed, nextTick, onBeforeUnmount, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import MedalArt from '../../medals/MedalArt.vue'
import { MEDAL_BOXES, MEDALS, medalName } from '../../medals/catalog'
import { formatShortDate } from '../../timezone'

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

const note = ref(null)
const noteEl = ref(null)
let anchor = null
const GAP = 8
const EDGE = 10

async function showNote(event, title, text) {
  anchor = event.currentTarget
  note.value = { title, text, x: 0, y: 0, below: true, ready: false }
  await nextTick()
  place()
}

function place() {
  if (!note.value || !anchor || !noteEl.value) return
  const box = anchor.getBoundingClientRect()
  const tip = noteEl.value.getBoundingClientRect()
  const room = window.innerHeight - box.bottom - GAP
  const below = room >= tip.height + EDGE || box.top - GAP < tip.height + EDGE
  const x = Math.min(Math.max(box.left + box.width / 2 - tip.width / 2, EDGE), window.innerWidth - tip.width - EDGE)
  const y = below ? box.bottom + GAP : box.top - GAP - tip.height
  note.value = { ...note.value, x, y, below }
  // A frame in its start state first, so it glides in.
  const current = note.value
  requestAnimationFrame(() => {
    if (note.value === current) note.value = { ...current, ready: true }
  })
}

function hideNote(event) {
  // A finger lifting is not leaving: on touch the note stays until the
  // medal loses focus (a tap elsewhere).
  if (event?.pointerType === 'touch') return
  // Moving between the medal and its own focus keeps the note.
  if (event?.relatedTarget && anchor?.contains(event.relatedTarget)) return
  note.value = null
  anchor = null
}

// The page moving under a note would leave it behind: close it.
const close = () => hideNote()
window.addEventListener('scroll', close, { passive: true, capture: true })
window.addEventListener('resize', close)
onBeforeUnmount(() => {
  window.removeEventListener('scroll', close, { capture: true })
  window.removeEventListener('resize', close)
})
</script>

<template>
  <ul v-if="shown.length" class="medals" :aria-label="t('medals.shelf.title')">
    <li
      v-for="(item, index) in shown"
      :key="item.id"
      class="medals__item medal-host"
      :style="{ '--i': index }"
      @pointerenter="showNote($event, item.name, item.date)"
      @pointerleave="hideNote"
      @focusin="showNote($event, item.name, item.date)"
      @focusout="hideNote"
    >
      <span class="medals__hang" :class="{ 'medals__hang--loop': MEDAL_BOXES[item.medal]?.loop }">
        <MedalArt :code="item.medal" :size="118" :label="`${item.name}. ${item.date}`" tabindex="0" />
      </span>
    </li>
  </ul>

  <div v-else class="medals medals--empty">
    <span
      class="medals__item"
      @pointerenter="showNote($event, t('medals.shelf.emptyTitle'), emptyHint)"
      @pointerleave="hideNote"
      @focusin="showNote($event, t('medals.shelf.emptyTitle'), emptyHint)"
      @focusout="hideNote"
    >
      <svg class="medals__ghost" viewBox="0 0 40 56" role="img" :aria-label="`${t('medals.shelf.emptyTitle')}. ${emptyHint}`" tabindex="0">
        <path d="M 12 2 H 28 L 25 22 H 15 Z" />
        <circle cx="20" cy="37" r="14" />
        <circle cx="20" cy="37" r="9" stroke-dasharray="2.2 2.6" />
      </svg>
    </span>
  </div>

  <Teleport to="body">
    <div
      v-if="note"
      ref="noteEl"
      class="medal-note"
      :class="{ 'is-ready': note.ready, 'is-above': !note.below }"
      :style="{ left: `${note.x}px`, top: `${note.y}px` }"
      aria-hidden="true"
    >
      <strong>{{ note.title }}</strong>
      <span>{{ note.text }}</span>
    </div>
  </Teleport>
</template>

<style scoped>
.medals {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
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

/* The note: on <body>, placed from the medal's box. */
.medal-note {
  position: fixed;
  z-index: 70;
  display: grid;
  gap: 2px;
  max-width: min(260px, calc(100vw - 20px));
  padding: 8px 12px;
  border: 1px solid var(--c-line-strong);
  border-radius: var(--r-sm);
  background: var(--c-surface-solid);
  box-shadow: 0 12px 28px rgba(0, 0, 0, 0.35);
  text-align: center;
  pointer-events: none;
  opacity: 0;
  transform: translateY(-4px);
  transition: opacity var(--dur-2) var(--ease-out), transform var(--dur-2) var(--ease-out);
}

.medal-note.is-above {
  transform: translateY(4px);
}

.medal-note.is-ready {
  opacity: 1;
  transform: none;
}

.medal-note strong {
  color: var(--c-text);
  font-size: 13px;
  font-weight: 650;
}

.medal-note span {
  color: var(--c-text-3);
  font-size: 12px;
  font-variant-numeric: tabular-nums;
}

@media (prefers-reduced-motion: reduce) {
  .medals__hang {
    animation: none;
  }

  .medal-note {
    transition: none;
  }
}
</style>
