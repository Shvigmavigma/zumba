<script setup>
// The one confirmation window, mounted by App.vue; ask with askConfirm.
// A native <dialog> lies over every other layer, holds the focus and gives it
// back on its own.
import { ref, useId, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'
import { answerConfirm, pendingConfirm } from './confirm'

const { t } = useI18n()
const route = useRoute()
const dialog = ref(null)
const messageId = `confirm-${useId()}`

watch(pendingConfirm, (question) => {
  if (question && !dialog.value.open) dialog.value.showModal()
  else if (!question) dialog.value.close()
}, { flush: 'post' })
// The question belongs to the page it was asked on.
watch(() => route.fullPath, () => answerConfirm(false))
</script>

<template>
  <!-- Keys and clicks stay here: the dialogs underneath listen on the window. -->
  <dialog ref="dialog" class="confirm" role="alertdialog" :aria-labelledby="messageId" @cancel.prevent="answerConfirm(false)" @close="answerConfirm(false)" @keydown.stop @click.stop @mousedown.stop.self="answerConfirm(false)">
    <div class="confirm__panel">
      <p :id="messageId">{{ pendingConfirm?.message }}</p>
      <div class="confirm__actions">
        <button class="ui-btn" type="button" autofocus @click="answerConfirm(false)">{{ t('common.cancel') }}</button>
        <button class="ui-btn ui-btn--primary" type="button" @click="answerConfirm(true)">{{ t('common.yes') }}</button>
      </div>
    </div>
  </dialog>
</template>

<style scoped>
.confirm {
  width: min(440px, calc(100% - 32px));
  max-height: calc(100dvh - 32px);
  margin: auto;
  padding: 0;
  border: 1px solid var(--c-line-strong);
  border-radius: var(--r-lg);
  background: var(--c-elevated);
  color: var(--c-text);
  box-shadow: var(--shadow-2);
}

.confirm::backdrop {
  background: var(--c-overlay);
}

.confirm__panel {
  display: grid;
  gap: 24px;
  padding: 24px;
}

.confirm p {
  margin: 0;
  font-size: 16px;
  line-height: 1.5;
  overflow-wrap: anywhere;
  white-space: pre-line;
}

.confirm__actions {
  display: flex;
  justify-content: flex-end;
  gap: 8px;
}

@media (max-width: 560px) {
  .confirm__actions > .ui-btn {
    flex: 1 1 0;
  }
}
</style>
