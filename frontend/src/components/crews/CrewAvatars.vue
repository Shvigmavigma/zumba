<script setup>
// The pilots of a crew as overlapping avatars, in the place a solo result has
// its one avatar.
import UserAvatar from '../UserAvatar.vue'

defineProps({
  /** From useRaceResults: { key, name, avatar, color, pilotId }. */
  drivers: { type: Array, default: () => [] },
  mini: { type: Boolean, default: false }
})
</script>

<template>
  <span class="crew-avatars" :class="{ 'is-mini': mini }">
    <component
      :is="driver.pilotId ? 'RouterLink' : 'span'"
      v-for="driver in drivers"
      :key="driver.key"
      class="crew-avatars__item"
      :to="driver.pilotId ? `/pilots/${driver.pilotId}` : undefined"
      :title="driver.name"
      :aria-label="driver.name"
    >
      <UserAvatar class="crew-avatars__face" :mini="mini" :src="driver.avatar" :color="driver.color" :label="driver.name" />
    </component>
  </span>
</template>

<style scoped>
/* Six faces must fit a podium card, so each covers part of the one before it. */
.crew-avatars {
  display: inline-flex;
  justify-content: center;
  max-width: 100%;
}

.crew-avatars__item {
  position: relative;
  display: inline-flex;
  border-radius: 50%;
  transition: transform 160ms cubic-bezier(0.23, 1, 0.32, 1);
}

.crew-avatars__item + .crew-avatars__item {
  margin-inline-start: calc(var(--crew-face, 56px) * -0.22);
}

.crew-avatars__face {
  width: var(--crew-face, 56px);
  height: var(--crew-face, 56px);
  box-shadow: 0 0 0 2px var(--crew-ring, var(--c-surface-solid));
}

.crew-avatars.is-mini {
  --crew-face: 30px;
}

.crew-avatars__item:focus-visible {
  z-index: 1;
  outline: 2px solid var(--c-blue-line);
  outline-offset: 2px;
}

@media (hover: hover) and (pointer: fine) {
  a.crew-avatars__item:hover {
    z-index: 1;
    transform: translateY(-3px);
  }
}

@media (prefers-reduced-motion: reduce) {
  .crew-avatars__item {
    transition: none;
  }
}
</style>
