<script setup>
import { provide, toRef } from 'vue'
import Page from './Page.vue'
import Screen from './Screen.vue'

// One slide in all its colours. It is built once and kept, so its props must stay the same
// while the slides change: then a key press costs no rendering here.
const props = defineProps({
  scene: { type: Object, required: true },
  kind: { type: String, required: true },
  look: { type: String, required: true },
  getCard: { type: Function, required: true },
  shown: { type: Boolean, required: true }
})
provide('shown', toRef(props, 'shown'))
</script>

<template>
  <Screen :scene="scene">
    <template #default="{ logo }"><Page :kind="kind" :look="look" :logo="logo" :get-card="getCard" /></template>
  </Screen>
</template>
