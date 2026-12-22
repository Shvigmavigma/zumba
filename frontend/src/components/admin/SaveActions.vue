<script setup>
// The one way a block saves: the button, then the word that it is done.
import { Check, Save } from 'lucide-vue-next'
import { useI18n } from 'vue-i18n'

defineProps({
  saving: { type: Boolean, default: false },
  saved: { type: Boolean, default: false },
  disabled: { type: Boolean, default: false }
})
const { t } = useI18n()
</script>

<template>
  <button class="ui-btn ui-btn--primary" type="submit" :disabled="saving || disabled">
    <Save :size="16" aria-hidden="true" />
    {{ saving ? t('common.saving') : t('common.save') }}
  </button>
  <span role="status"><span v-if="saved && !saving" class="adm-saved"><Check :size="16" aria-hidden="true" />{{ t('common.saved') }}</span></span>
</template>
