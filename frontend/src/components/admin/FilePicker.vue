<script setup>
// A file field in the site's own look: a button, and the chosen file's name
// beside it. `pick` passes the input's own change event on.
import { Paperclip } from 'lucide-vue-next'
import { useI18n } from 'vue-i18n'

defineProps({
  accept: { type: String, default: 'image/png,image/jpeg,image/webp,image/gif' },
  file: { type: Object, default: null },
  label: { type: String, required: true },
  disabled: { type: Boolean, default: false }
})
const emit = defineEmits(['pick'])
const { t } = useI18n()
</script>

<template>
  <span class="file-picker">
    <label class="ui-btn ui-btn--sm" :class="{ 'is-disabled': disabled }">
      <input class="ui-sr" type="file" :accept="accept" :aria-label="label" :disabled="disabled" @change="emit('pick', $event)" />
      <Paperclip :size="15" aria-hidden="true" />
      {{ file ? t('adminUsers.replaceFile') : t('adminUsers.pickFile') }}
    </label>
    <span v-if="file" class="file-picker__name" :title="file.name">{{ file.name }}</span>
    <slot />
  </span>
</template>

<style scoped>
.file-picker {
  position: relative;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 12px;
  min-width: 0;
}

.file-picker label {
  cursor: pointer;
}

.file-picker label:focus-within {
  outline: 2px solid var(--bm-blue-bright);
  outline-offset: 2px;
}

.file-picker label.is-disabled {
  cursor: not-allowed;
  opacity: 0.45;
}

.file-picker__name {
  overflow: hidden;
  max-width: 240px;
  color: var(--c-text-2);
  font-size: 13px;
  text-overflow: ellipsis;
  white-space: nowrap;
}
</style>
