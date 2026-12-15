<script setup>
import { computed, defineAsyncComponent, onMounted, onUnmounted } from 'vue'
import { provideWrapped } from './useWrapped'
import { compareKey, style } from './style'
import { drop } from './flat/curtain'
import Flat from './flat/Flat.vue'

// The first version stays available for comparison without weighing on the published one.
const Classic = defineAsyncComponent(() => import('./Classic.vue'))

provideWrapped()
const view = computed(() => style.value === 'classic' ? Classic : Flat)
onMounted(() => {
  window.addEventListener('keydown', compareKey)
  // The first version has no band to open the page with.
  if (style.value === 'classic') drop()
})
onUnmounted(() => window.removeEventListener('keydown', compareKey))
</script>

<template><component :is="view" :key="style" v-bind="style === 'classic' ? {} : { look: style }" /></template>
