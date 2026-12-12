<script setup>
// A pill that glides from where the previous pill with the same layout id
// was (see layoutPill.js). Position moves with a transform; the size animates
// as width/height so a rounded pill keeps true corners on the way.
import { onBeforeUnmount, onMounted, ref } from 'vue'
import { reducedMotion } from './env'
import { rememberBox, springEasing, takeBox } from './layoutPill'

const props = defineProps({
  layoutId: { type: String, required: true },
  stiffness: { type: Number, default: 480 },
  damping: { type: Number, default: 40 },
  mass: { type: Number, default: 1 },
  /** Fade in when there is no previous pill to come from (hover pills). */
  fadeIn: { type: Boolean, default: false }
})

const element = ref(null)

onMounted(() => {
  const node = element.value
  const from = takeBox(props.layoutId)
  if (!node || reducedMotion.value || typeof node.animate !== 'function') return
  const { easing, duration } = springEasing(props)
  if (!from) {
    if (props.fadeIn) node.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 160, easing: 'ease-out' })
    return
  }
  const to = node.getBoundingClientRect()
  if (!to.width || !to.height) return
  const dx = from.left - to.left
  const dy = from.top - to.top
  if (Math.abs(dx) < 0.5 && Math.abs(dy) < 0.5 && Math.abs(from.width - to.width) < 0.5) return
  node.animate([
    { transform: `translate(${dx}px, ${dy}px)`, width: `${from.width}px`, height: `${from.height}px` },
    { transform: 'translate(0, 0)', width: `${to.width}px`, height: `${to.height}px` }
  ], { duration, easing })
})

onBeforeUnmount(() => rememberBox(props.layoutId, element.value))
</script>

<template>
  <span ref="element" />
</template>
