<script setup>
import { SearchX } from 'lucide-vue-next'
import { useI18n } from 'vue-i18n'
import EmptyState from '../ui/EmptyState.vue'
import PageHeader from '../ui/PageHeader.vue'

const { t } = useI18n()
</script>

<template>
  <div class="ui-page ui-shell">
    <PageHeader eyebrow="404" :title="t('notFoundPage.title')" />
    <EmptyState :icon="SearchX" :title="t('notFoundPage.text')" :text="t('notFoundPage.hint')">
      <RouterLink class="ui-btn ui-btn--primary ui-btn--sm" to="/">{{ t('notFoundPage.home') }}</RouterLink>
      <RouterLink class="ui-btn ui-btn--outline ui-btn--sm" to="/calendar">{{ t('notFoundPage.calendar') }}</RouterLink>
    </EmptyState>
  </div>
</template>
