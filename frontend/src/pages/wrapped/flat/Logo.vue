<script setup>
defineProps({ kind: { type: String, required: true } })
</script>

<template>
  <img :class="kind" :src="`/assets/bmrl-logo-${kind === 'light' ? 'light' : 'dark'}-cutout.png`" alt="BMRL">
</template>

<style scoped>
img { display: block; width: 100%; }
.mono { filter: brightness(0) invert(1); }
</style>
