<script setup>
import { motion } from './motion'

// A diagonal glint across one line or block of text. The window and its content
// move in opposite directions, so only transforms are animated.
defineProps({ text: { type: String, required: true } })
</script>

<template>
  <span class="shine"><slot>{{ text }}</slot><span v-if="motion" class="glint" aria-hidden="true"><span :data-text="text"></span></span></span>
</template>

<style scoped>
.shine { position: relative; display: inline-block; max-width: 100%; }
.glint { position: absolute; inset: 0 auto 0 0; width: 25%; overflow: hidden; pointer-events: none; }
.glint, .glint span { transform-origin: 0 0; animation: glint 6s linear infinite; }
.glint span { display: block; width: 400%; height: 100%; animation-name: hold; }
.glint span::before { content: attr(data-text); color: var(--glint, white); }
@keyframes glint {
  0%, 72% { transform: translateX(-200%) skewX(-12deg); }
  100% { transform: translateX(520%) skewX(-12deg); }
}
@keyframes hold {
  0%, 72% { transform: skewX(12deg) translateX(50%); }
  100% { transform: skewX(12deg) translateX(-130%); }
}
</style>
