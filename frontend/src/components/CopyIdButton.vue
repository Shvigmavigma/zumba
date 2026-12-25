<script setup>
// Copies an iRacing ID; the icon turns into a tick for a moment.
import { onBeforeUnmount, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { Check, Copy } from 'lucide-vue-next'

const props = defineProps({ id: { type: [String, Number], required: true } })
const { t } = useI18n()
const COPIED_MS = 1800
const copied = ref(false)
let timer = 0

async function copy() {
  window.clearTimeout(timer)
  try {
    await navigator.clipboard.writeText(String(props.id))
    copied.value = true
  } catch {
    // No clipboard access: the ID beside the button can be selected.
    copied.value = false
  }
  timer = window.setTimeout(() => { copied.value = false }, COPIED_MS)
}

onBeforeUnmount(() => window.clearTimeout(timer))
</script>

<template>
  <button class="ui-btn ui-btn--outline ui-btn--icon ui-btn--sm" type="button" :title="copied ? t('iracing.copied') : t('iracing.copy', { id })" :aria-label="t('iracing.copy', { id })" @click="copy">
    <Check v-if="copied" :size="16" />
    <Copy v-else :size="16" />
    <span class="ui-sr" role="status">{{ copied ? t('iracing.copied') : '' }}</span>
  </button>
</template>
