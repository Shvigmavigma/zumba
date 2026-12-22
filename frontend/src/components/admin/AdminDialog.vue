<script setup>
// Every dialog of the admin panel: a form over the page with its name on top
// and its buttons at the bottom, both in view while the middle scrolls.
// Escape and a click outside close it; Tab stays inside; focus goes back to
// where it was.
import { nextTick, onBeforeUnmount, onMounted, ref, useId } from 'vue'
import { AlertTriangle, X } from 'lucide-vue-next'
import { useI18n } from 'vue-i18n'

const props = defineProps({
  title: { type: String, required: true },
  subtitle: { type: String, default: '' },
  size: { type: String, default: 'md' },
  busy: { type: Boolean, default: false },
  /** Why the last attempt failed: shown over the buttons it was made with. */
  error: { type: String, default: '' }
})
const emit = defineEmits(['close', 'submit'])
const { t } = useI18n()
const titleId = `adm-dialog-${useId()}`
const panel = ref(null)
let opener = null

const FOCUSABLE = 'a[href], button:not(:disabled), input:not(:disabled), select:not(:disabled), textarea:not(:disabled), [tabindex="0"]'

function close() {
  if (!props.busy) emit('close')
}

function onKeydown(event) {
  const inside = panel.value?.contains(event.target)
  // Layers above the dialog (cropper, avatar viewer, country list) keep their own keys.
  const nobody = event.target === document.body && !document.querySelector('.banner-crop-lightbox')
  if (event.key === 'Escape' && !event.defaultPrevented && (inside || nobody)) {
    close()
    return
  }
  if (event.key !== 'Tab' || !(inside || nobody)) return
  const items = [...panel.value.querySelectorAll(FOCUSABLE)].filter((item) => item.offsetParent !== null)
  if (!items.length) return
  const edge = event.shiftKey ? items[0] : items.at(-1)
  if (nobody || event.target === edge || event.target === panel.value) {
    event.preventDefault()
    ;(event.shiftKey ? items.at(-1) : items[0]).focus()
  }
}

onMounted(async () => {
  opener = document.activeElement
  window.addEventListener('keydown', onKeydown)
  await nextTick()
  panel.value?.focus({ preventScroll: true })
})
onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKeydown)
  if (opener?.isConnected) opener.focus({ preventScroll: true })
})
</script>

<template>
  <Teleport to="body">
    <div class="adm-dialog adm" @mousedown.self="close">
      <form ref="panel" class="adm-dialog__panel" :class="`is-${size}`" role="dialog" aria-modal="true" :aria-labelledby="titleId" tabindex="-1" @submit.prevent="emit('submit')">
        <header class="adm-dialog__head">
          <div>
            <h2 :id="titleId">{{ title }}</h2>
            <p v-if="subtitle" class="adm-note">{{ subtitle }}</p>
          </div>
          <div class="adm-dialog__tools">
            <slot name="tools" />
            <button class="ui-btn ui-btn--ghost ui-btn--icon ui-btn--sm" type="button" :title="t('common.close')" :aria-label="t('common.close')" :disabled="busy" @click="close"><X :size="18" /></button>
          </div>
        </header>
        <div class="adm-dialog__body"><slot /></div>
        <footer v-if="$slots.actions" class="adm-dialog__foot">
          <p v-if="error" class="ui-alert adm-dialog__error" role="alert"><AlertTriangle :size="18" aria-hidden="true" />{{ error }}</p>
          <slot name="actions" />
        </footer>
      </form>
    </div>
  </Teleport>
</template>

<style scoped>
.adm-dialog {
  position: fixed;
  inset: 0;
  z-index: 110;
  display: grid;
  place-items: center;
  padding: 20px;
  background: var(--c-overlay);
  animation: adm-dialog-fade 160ms var(--ease-out);
}

.adm-dialog__panel {
  display: grid;
  grid-template-rows: auto minmax(0, 1fr) auto;
  width: min(560px, 100%);
  max-height: calc(100dvh - 40px);
  overflow: hidden;
  border: 1px solid var(--c-line-strong);
  border-radius: var(--r-lg);
  background: var(--c-elevated);
  box-shadow: var(--shadow-2);
  outline: none;
  animation: adm-dialog-in 200ms var(--ease-out);
}

.adm-dialog__panel.is-sm {
  width: min(440px, 100%);
}

.adm-dialog__panel.is-lg {
  width: min(920px, 100%);
}

.adm-dialog__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  padding: 20px 16px 16px 24px;
}

.adm-dialog__head > div:first-child {
  display: grid;
  gap: 4px;
  min-width: 0;
  overflow-wrap: anywhere;
}

.adm-dialog__tools {
  display: flex;
  flex: 0 0 auto;
  align-items: center;
  gap: 8px;
}

.adm-dialog__body {
  display: grid;
  align-content: start;
  gap: 20px;
  min-height: 0;
  padding: 4px 24px 24px;
  overflow-y: auto;
  overscroll-behavior: contain;
}

.adm-dialog__foot {
  display: flex;
  flex-wrap: wrap;
  justify-content: flex-end;
  gap: 8px;
  padding: 14px 24px;
  border-top: 1px solid var(--c-line);
}

@keyframes adm-dialog-fade {
  from {
    opacity: 0;
  }
}

@keyframes adm-dialog-in {
  from {
    opacity: 0;
    transform: translateY(8px);
  }
}

@media (max-width: 560px) {
  .adm-dialog {
    align-items: end;
    padding: 12px 0 0;
  }

  .adm-dialog__panel,
  .adm-dialog__panel.is-sm,
  .adm-dialog__panel.is-lg {
    width: 100%;
    max-height: calc(100dvh - 12px);
    border-width: 1px 0 0;
    border-radius: var(--r-lg) var(--r-lg) 0 0;
  }

  .adm-dialog__head {
    padding: 16px 12px 12px 16px;
  }

  .adm-dialog__body {
    padding: 4px 16px 20px;
  }

  .adm-dialog__foot {
    padding: 12px 16px calc(12px + env(safe-area-inset-bottom, 0px));
  }

  .adm-dialog__foot > :deep(.ui-btn) {
    flex: 1 1 auto;
  }
}

.adm-dialog__error {
  flex: 1 1 100%;
  margin: 0;
}

@media (prefers-reduced-motion: reduce) {
  .adm-dialog,
  .adm-dialog__panel {
    animation: none;
  }
}
</style>
