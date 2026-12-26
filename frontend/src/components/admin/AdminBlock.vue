<script setup>
// One block of the admin feed: its name and what it is for on the left, its
// fields on the right. The heading folds the block. A block without a slot of
// its own for actions has none.
import { useId } from 'vue'
import { ChevronDown } from 'lucide-vue-next'
import { useI18n } from 'vue-i18n'
import { pinned } from '../../ui/motion/pin'

defineProps({
  title: { type: String, required: true },
  hint: { type: String, default: '' },
  collapsed: { type: Boolean, default: false },
  /** `form` when the block saves as a whole. */
  tag: { type: String, default: 'section' }
})
const emit = defineEmits(['toggle', 'submit'])
const { t } = useI18n()
const bodyId = `adm-block-${useId()}`

function onSubmit(event) {
  event.preventDefault()
  emit('submit')
}
</script>

<template>
  <component :is="tag" v-glide-height="collapsed" class="adm-block" :class="{ 'is-collapsed': collapsed }" v-on="tag === 'form' ? { submit: onSubmit } : {}">
    <header class="adm-block__head">
      <h2>
        <button class="adm-block__toggle" type="button" :aria-expanded="!collapsed" :aria-controls="bodyId" :title="collapsed ? t('adminUsers.expandZone') : t('adminUsers.collapseZone')" @click="emit('toggle')">
          <span>{{ title }}</span>
          <ChevronDown :size="18" aria-hidden="true" />
        </button>
      </h2>
      <Transition name="ui-swap" v-bind="pinned">
        <div v-flow v-show="!collapsed" v-if="hint || $slots.aside" class="adm-block__about">
          <p v-if="hint" class="adm-note">{{ hint }}</p>
          <slot name="aside" />
        </div>
      </Transition>
    </header>
    <Transition name="ui-swap" v-bind="pinned">
      <div v-flow v-show="!collapsed" :id="bodyId" class="adm-block__body">
        <slot />
        <footer v-if="$slots.actions" class="adm-actions adm-block__actions"><slot name="actions" /></footer>
      </div>
    </Transition>
  </component>
</template>

<style scoped>
.adm-block {
  /* The folding text is pinned and cut off by the gliding height (v-glide-height). */
  position: relative;
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 20px;
  min-width: 0;
  padding: 24px;
}

.adm-block + .adm-block {
  border-top: 1px solid var(--c-line);
}

.adm-block.is-collapsed {
  padding-block: 14px;
}

.adm-block__head {
  display: grid;
  align-content: start;
  gap: 8px;
  min-width: 0;
}

.adm-block__about {
  display: grid;
  justify-items: start;
  gap: 14px;
  max-width: 68ch;
}

.adm-block__toggle {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  min-height: 28px;
  margin: -2px -8px;
  padding: 2px 8px;
  border: 0;
  border-radius: var(--r-xs);
  background: transparent;
  color: inherit;
  font: inherit;
  text-align: left;
  cursor: pointer;
}

.adm-block__toggle svg {
  flex: 0 0 auto;
  color: var(--c-text-3);
  transition: transform 200ms var(--ease-out), color var(--dur-1);
}

.adm-block__toggle:hover svg {
  color: var(--c-text);
}

.adm-block.is-collapsed .adm-block__toggle svg {
  transform: rotate(-90deg);
}

.adm-block__toggle:focus-visible {
  outline: 2px solid var(--bm-blue-bright);
  outline-offset: 2px;
}

.adm-block__body {
  display: grid;
  align-content: start;
  gap: 20px;
  min-width: 0;
}

/* By the room in the feed, not in the window. */
@container adm-feed (min-width: 940px) {
  .adm-block {
    grid-template-columns: 280px minmax(0, 1fr);
    gap: 48px;
    padding: 28px;
  }

  .adm-block.is-collapsed {
    padding-block: 14px;
  }
}

@container adm-feed (max-width: 560px) {
  .adm-block {
    padding: 20px 16px;
  }
}

@media (pointer: coarse) {
  .adm-block__toggle {
    min-height: 44px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .adm-block__toggle svg {
    transition: none;
  }
}
</style>
