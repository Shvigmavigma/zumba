<script setup>
// iOS-style segmented control. The selection pill glides between options with a
// shared-layout spring (ui/motion/LayoutPill.vue) (the Kokonut UI "smooth tab" idea).
import { nextTick, onMounted, ref, useId, watch } from 'vue'
import LayoutPill from './motion/LayoutPill.vue'

const props = defineProps({
  modelValue: { type: [String, Number, Boolean], default: null },
  /** [{ value, label, icon?, count?, badge? }] */
  options: { type: Array, required: true },
  size: { type: String, default: 'md' },
  block: { type: Boolean, default: false },
  navigationStyle: { type: Boolean, default: false },
  ariaLabel: { type: String, default: '' }
})
const emit = defineEmits(['update:modelValue'])
const pillId = `segment-${useId()}`
const spring = { stiffness: 520, damping: 38, mass: 0.9 }
const navigationSpring = { stiffness: 480, damping: 40 }
const hovered = ref(null)
const root = ref(null)

// When the options are wider than the screen the control scrolls; keep the
// chosen one in view (it sat off-screen on a phone, so the control looked unset).
function revealActive() {
  const element = root.value
  const active = element?.querySelector('.segmented__option.is-active')
  if (!element || !active || element.scrollWidth <= element.clientWidth) return
  const left = active.offsetLeft - (element.clientWidth - active.offsetWidth) / 2
  element.scrollTo({ left: Math.max(0, left), behavior: 'instant' })
}

// Measured in the next frame, not during mount: reading scrollWidth while the
// page is still mounting forces a full synchronous layout of everything.
onMounted(() => requestAnimationFrame(revealActive))
watch(() => props.modelValue, () => nextTick(revealActive))

function select(value) {
  if (value !== props.modelValue) emit('update:modelValue', value)
}

function onKeydown(event, index) {
  const keys = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }
  if (!keys[event.key]) return
  event.preventDefault()
  const next = (index + keys[event.key] + props.options.length) % props.options.length
  select(props.options[next].value)
  event.currentTarget.parentElement?.children[next]?.focus()
}
</script>

<template>
  <div ref="root" class="segmented" :class="[`segmented--${size}`, { 'segmented--block': block, 'segmented--nav': navigationStyle }]" role="tablist" :aria-label="ariaLabel" @mouseleave="hovered = null">
    <button
      v-for="(option, index) in options"
      :key="String(option.value)"
      class="segmented__option"
      :class="{ 'is-active': option.value === modelValue }"
      type="button"
      role="tab"
      :aria-selected="option.value === modelValue"
      :tabindex="option.value === modelValue ? 0 : -1"
      @click="select(option.value)"
      @mouseenter="hovered = option.value"
      @keydown="onKeydown($event, index)"
    >
      <LayoutPill v-if="option.value === modelValue" class="segmented__pill" :layout-id="pillId" v-bind="navigationStyle ? navigationSpring : spring" />
      <LayoutPill v-else-if="navigationStyle && hovered === option.value" class="segmented__hover" :layout-id="pillId + '-hover'" v-bind="navigationSpring" fade-in />
      <span class="segmented__label">
        <span v-if="option.badge" class="segmented__badge">{{ option.badge }}</span>
        <component :is="option.icon" v-if="option.icon" :size="15" aria-hidden="true" />
        {{ option.label }}
        <span v-if="option.count !== undefined && option.count !== null" class="segmented__count">{{ option.count }}</span>
      </span>
    </button>
  </div>
</template>

<style scoped>
.segmented {
  position: relative;
  display: inline-flex;
  align-items: stretch;
  gap: 2px;
  max-width: 100%;
  padding: 4px;
  overflow-x: auto;
  border: 1px solid var(--c-line);
  border-radius: var(--r-pill);
  background: var(--c-sunken);
  scrollbar-width: none;
}

.segmented::-webkit-scrollbar {
  display: none;
}

.segmented--block {
  display: flex;
  width: 100%;
}

.segmented--block .segmented__option {
  flex: 1 1 0;
}

.segmented__option {
  position: relative;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  min-height: 36px;
  padding: 0 16px;
  border: 0;
  border-radius: var(--r-pill);
  background: transparent;
  color: var(--c-text-2);
  cursor: pointer;
  font-family: var(--font-body);
  font-size: 13px;
  font-weight: 600;
  white-space: nowrap;
  transition: color var(--dur-2) var(--ease-out);
  -webkit-tap-highlight-color: transparent;
}

.segmented--sm .segmented__option {
  min-height: 30px;
  padding: 0 12px;
  font-size: 12px;
}

.segmented__option:hover {
  color: var(--c-text);
}

.segmented__option.is-active {
  color: #fff;
}

.segmented__option:focus-visible {
  outline-offset: -2px;
}

.segmented__pill {
  position: absolute;
  inset: 0;
  border-radius: inherit;
  background: var(--bm-blue);
  box-shadow: 0 6px 18px color-mix(in srgb, var(--bm-blue) 45%, transparent), inset 0 1px 0 rgba(255, 255, 255, 0.22);
}

.segmented__label {
  position: relative;
  z-index: 1;
  display: inline-flex;
  align-items: center;
  gap: 7px;
}

.segmented--nav {
  padding: 2px;
  overflow: visible;
}
.segmented--nav .segmented__option {
  min-height: 40px;
  padding-inline: 15px;
  font-size: 14px;
  color: var(--c-text-2);
}
.segmented--nav .segmented__option.is-active,
.segmented--nav .segmented__option:hover {
  color: var(--c-text);
}
.segmented--nav .segmented__pill {
  border: 1px solid var(--c-blue-line);
  background: var(--c-blue-soft);
  box-shadow: inset 0 1px 0 var(--c-highlight);
}
.segmented--nav .segmented__pill::after {
  content: '';
  position: absolute;
  bottom: 5px;
  left: calc(50% - 8px);
  width: 16px;
  height: 2px;
  border-radius: 2px;
  background: var(--bm-blue-bright);
  box-shadow: 0 0 10px var(--bm-blue-bright);
}
.segmented__hover {
  position: absolute;
  inset: 0;
  border-radius: inherit;
  background: color-mix(in srgb, var(--c-text) 6%, transparent);
}

.segmented__badge {
  padding: 2px 6px;
  border-radius: 6px;
  background: color-mix(in srgb, var(--bm-red) 85%, #000);
  color: #fff;
  font-family: var(--font-mono);
  font-size: 10px;
  font-weight: 700;
  letter-spacing: 0.04em;
}

.segmented__count {
  min-width: 20px;
  padding: 2px 6px;
  border-radius: var(--r-pill);
  background: color-mix(in srgb, currentColor 16%, transparent);
  font-family: var(--font-mono);
  font-size: 11px;
  text-align: center;
}
</style>
