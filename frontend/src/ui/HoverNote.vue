<script setup>
// A small note on hover, keyboard focus or a tap. What is in the slot is the
// trigger; this element wraps it (`tag`: a span by default, an li in a list).
// The note lives on <body>, not where the trigger is (cards and heroes clip
// what sticks out of them), under the trigger when the window has room and
// above it when it does not, always inside the window. A finger lifting is
// not leaving: on touch the note stays until the trigger loses focus (a tap
// elsewhere). The page scrolling or resizing closes it.
//
// The note itself is for the eye only (aria-hidden): put the same words in
// the trigger for screen readers (an aria-label, or a .ui-sr span).
import { nextTick, onBeforeUnmount, ref } from 'vue'

defineProps({
  title: { type: String, default: '' },
  text: { type: String, default: '' },
  tag: { type: String, default: 'span' }
})

const note = ref(null)
const noteEl = ref(null)
let anchor = null
const GAP = 8
const EDGE = 10

async function show(event) {
  anchor = event.currentTarget
  if (!note.value) listen(true)
  note.value = { x: 0, y: 0, below: true, ready: false }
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

function hide(event) {
  if (event?.pointerType === 'touch') return
  // Moving between the trigger and its own focus keeps the note.
  if (event?.relatedTarget && anchor?.contains(event.relatedTarget)) return
  if (note.value) listen(false)
  note.value = null
  anchor = null
}

// The page moving under a note would leave it behind: close it.
const close = () => hide()
function listen(on) {
  const method = on ? 'addEventListener' : 'removeEventListener'
  window[method]('scroll', close, { passive: true, capture: true })
  window[method]('resize', close)
}
onBeforeUnmount(() => listen(false))
</script>

<template>
  <component :is="tag" class="hover-note" @pointerenter="show" @pointerleave="hide" @focusin="show" @focusout="hide">
    <slot />
    <Teleport to="body">
      <div
        v-if="note"
        ref="noteEl"
        class="hover-note__panel"
        :class="{ 'is-ready': note.ready, 'is-above': !note.below }"
        :style="{ left: `${note.x}px`, top: `${note.y}px` }"
        aria-hidden="true"
      >
        <strong v-if="title">{{ title }}</strong>
        <span v-if="text">{{ text }}</span>
      </div>
    </Teleport>
  </component>
</template>

<style scoped>
.hover-note__panel {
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

.hover-note__panel.is-above {
  transform: translateY(4px);
}

.hover-note__panel.is-ready {
  opacity: 1;
  transform: none;
}

.hover-note__panel strong {
  color: var(--c-text);
  font-size: 13px;
  font-weight: 650;
}

.hover-note__panel span {
  color: var(--c-text-3);
  font-size: 12px;
  font-variant-numeric: tabular-nums;
}

@media (prefers-reduced-motion: reduce) {
  .hover-note__panel {
    transition: none;
  }
}
</style>
