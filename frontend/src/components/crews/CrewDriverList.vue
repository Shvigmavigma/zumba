<script setup>
// The drivers of a crew by name, each with the rating the crew's place gave them.
defineProps({
  /** From useRaceResults: { key, name, pilotId, delta, deltaTone, unrated? }. */
  drivers: { type: Array, default: () => [] }
})
</script>

<template>
  <span class="crew-drivers">
    <span v-for="driver in drivers" :key="driver.key" class="crew-drivers__item">
      <RouterLink v-if="driver.pilotId" class="crew-drivers__name" :to="`/pilots/${driver.pilotId}`">{{ driver.name }}</RouterLink>
      <span v-else class="crew-drivers__name">{{ driver.name }}</span>
      <span v-if="driver.unrated" class="crew-drivers__unrated">{{ driver.unrated }}</span>
      <span v-else-if="driver.delta" class="crew-drivers__delta ui-num" :class="`is-${driver.deltaTone}`">{{ driver.delta }}</span>
    </span>
  </span>
</template>

<style scoped>
.crew-drivers {
  display: inline-flex;
  flex-wrap: wrap;
  justify-content: var(--crew-align, flex-start);
  gap: 4px 12px;
  max-width: 100%;
}

.crew-drivers__item {
  display: inline-flex;
  align-items: baseline;
  gap: 6px;
  min-width: 0;
}

.crew-drivers__name {
  color: inherit;
  text-decoration: none;
}

a.crew-drivers__name:hover {
  color: var(--c-accent-text);
}

.crew-drivers__unrated {
  color: color-mix(in srgb, var(--bm-amber) 80%, var(--c-text));
  font-size: 0.95em;
  font-weight: 600;
}

:root[data-theme='light'] .crew-drivers__unrated {
  color: color-mix(in srgb, var(--bm-amber) 45%, var(--c-text));
}

/* The same greens and reds as a solo pilot's rating change. */
.crew-drivers__delta {
  color: var(--c-text-2);
  font-weight: 700;
}

.crew-drivers__delta.is-up {
  color: color-mix(in srgb, var(--bm-green) 85%, var(--c-text));
}

.crew-drivers__delta.is-down {
  color: color-mix(in srgb, var(--bm-red) 85%, var(--c-text));
}
</style>
