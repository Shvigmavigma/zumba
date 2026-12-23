<script setup>
// The optional livery field of every Assetto Corsa registration form.
import { computed, ref, watchEffect } from 'vue'
import { useI18n } from 'vue-i18n'
import { Paintbrush } from 'lucide-vue-next'
import FormField from '../ui/FormField.vue'
import { LIVERY_MAX_LENGTH, liveryIssue } from '../livery'

const livery = defineModel({ type: String, default: '' })
const { t } = useI18n()

const input = ref(null)
const error = computed(() => {
  const issue = liveryIssue(livery.value)
  return issue ? t(`liveryField.${issue}`, { max: LIVERY_MAX_LENGTH }) : ''
})

// The browser holds the form back while the name cannot be a folder.
watchEffect(() => input.value?.setCustomValidity(error.value))
</script>

<template>
  <FormField v-slot="{ id, describedBy, invalid }" :label="t('liveryField.label')" :hint="t('liveryField.hint')" :error="error" :optional-label="t('liveryField.optional')" :icon="Paintbrush">
    <input
      :id="id"
      ref="input"
      v-model="livery"
      class="ui-input"
      autocomplete="off"
      autocapitalize="off"
      spellcheck="false"
      :placeholder="t('liveryField.placeholder')"
      :aria-describedby="describedBy"
      :aria-invalid="invalid"
    />
  </FormField>
</template>
