<script setup>
// The car classes of a game as a list to choose from: beside the cars on a wide
// block, wrapped above them on a narrow one.
defineProps({
  modelValue: { type: [String, Number], default: null },
  /** [{ key, name, meta?, metaLabel?, warn? }] */
  items: { type: Array, required: true },
  label: { type: String, required: true }
})
const emit = defineEmits(['update:modelValue'])
</script>

<template>
  <div class="class-picker">
    <ul v-flow class="class-picker__list" :aria-label="label">
      <li v-for="item in items" :key="item.key">
        <button class="class-picker__item" :class="{ 'is-active': item.key === modelValue }" type="button" :aria-current="item.key === modelValue || undefined" @click="emit('update:modelValue', item.key)">
          <span class="class-picker__name">{{ item.name }}</span>
          <span v-if="item.meta !== undefined" class="class-picker__meta" :class="{ 'is-warn': item.warn }" :title="item.metaLabel">{{ item.meta }}</span>
        </button>
      </li>
    </ul>
    <slot />
  </div>
</template>

<style scoped>
.class-picker {
  display: grid;
  align-content: start;
  gap: 12px;
  min-width: 0;
}

.class-picker__list {
  display: grid;
  gap: 2px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.class-picker__item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  width: 100%;
  min-height: 40px;
  padding: 8px 12px;
  border: 1px solid transparent;
  border-radius: var(--r-sm);
  background: transparent;
  color: var(--c-text-2);
  cursor: pointer;
  font-family: var(--font-body);
  font-size: 14px;
  font-weight: 600;
  text-align: left;
  transition: color var(--dur-1), background-color var(--dur-1);
}

.class-picker__item.is-active {
  border-color: var(--c-blue-line);
  background: var(--c-blue-soft);
  color: var(--c-text);
}

.class-picker__item:focus-visible {
  outline: 2px solid var(--bm-blue-bright);
  outline-offset: 2px;
}

@media (hover: hover) and (pointer: fine) {
  .class-picker__item:hover {
    color: var(--c-text);
  }

  .class-picker__item:not(.is-active):hover {
    background: color-mix(in srgb, var(--c-text) 6%, transparent);
  }
}

.class-picker__name {
  min-width: 0;
  overflow-wrap: anywhere;
}

.class-picker__meta {
  flex: 0 0 auto;
  color: var(--c-text-2);
  font-family: var(--font-mono);
  font-size: 12px;
  font-variant-numeric: tabular-nums;
}

.class-picker__meta.is-warn {
  color: color-mix(in srgb, var(--bm-amber) 45%, var(--c-text));
}

@container adm-feed (max-width: 760px) {
  .class-picker__list {
    display: flex;
    flex-wrap: wrap;
    gap: 6px;
  }

  .class-picker__item {
    border-color: var(--c-line);
  }
}

@media (pointer: coarse) {
  .class-picker__item {
    min-height: 44px;
  }
}
</style>
