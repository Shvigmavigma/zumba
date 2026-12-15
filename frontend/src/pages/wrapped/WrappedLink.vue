<script setup>
// A way into Wrapped from the site: the blue band covers the page, the recap opens under it.
import { computed } from 'vue'
import { useRouter } from 'vue-router'
import { cover, drop } from './flat/curtain'
import { BLUE, WHITE } from './flat/looks'
import { motion } from './motion'
import { YEAR, link } from './release'

const props = defineProps({ id: { type: Number, default: null } })
const router = useRouter()
const to = computed(() => link(props.id))

async function enter(event) {
  if (event.defaultPrevented || event.button || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return
  event.preventDefault()
  if (!motion.value) return router.push(to.value)
  const from = router.currentRoute.value
  import('./useWrapped').then(page => page.prepare(YEAR, props.id)).catch(() => {})
  await cover({ side: 1, fill: BLUE, band: WHITE, lead: '16cqw' })
  // The visitor may have gone elsewhere while the band was on its way.
  if (router.currentRoute.value !== from) return drop()
  try {
    await router.push(to.value)
    scrollTo(0, 0)
  } finally {
    if (router.currentRoute.value.name !== 'wrapped') drop()
  }
}
</script>

<template><a :href="to" @click="enter"><slot /></a></template>
