<script setup>
import { computed, onMounted, ref } from 'vue'
import { RefreshCw, Trash2 } from 'lucide-vue-next'
import { useI18n } from 'vue-i18n'
import { api } from '../api'
import { state } from '../store'
import { formatDateTime } from '../timezone'
import AdminBlock from './admin/AdminBlock.vue'

const { t } = useI18n()
const emit = defineEmits(['clear'])
const entries = ref([])
const loading = ref(false)
const error = ref('')
const isCollapsed = ref(false)
const canClear = computed(() => state.user?.is_system_admin === true)

async function load() {
  loading.value = true
  error.value = ''
  try {
    entries.value = await api('/audit?limit=100')
  } catch (err) {
    error.value = err.message
  } finally {
    loading.value = false
  }
}

defineExpose({ load })
onMounted(load)
</script>

<template>
  <AdminBlock :title="t('adminUsers.auditTitle')" :hint="t('adminUsers.auditHint')" :collapsed="isCollapsed" @toggle="isCollapsed = !isCollapsed">
    <template #aside>
      <div v-flow class="adm-actions">
        <button class="ui-btn ui-btn--sm" type="button" :disabled="loading" @click="load"><RefreshCw :size="15" />{{ t('adminUsers.auditRefresh') }}</button>
        <button v-if="canClear" class="ui-btn ui-btn--danger ui-btn--sm" type="button" :disabled="loading" @click="emit('clear')"><Trash2 :size="15" />{{ t('adminUsers.auditClear') }}</button>
      </div>
    </template>
    <p v-if="error" class="ui-alert" role="alert">{{ error }}</p>
    <p v-if="!entries.length && !loading" class="adm-note">{{ t('adminUsers.auditEmpty') }}</p>
    <ul v-else class="audit" tabindex="0" :aria-label="t('adminUsers.auditTitle')">
      <li v-for="entry in entries" :key="entry.id">
        <time :datetime="entry.created_at">{{ formatDateTime(entry.created_at) }}</time>
        <strong>{{ entry.action }}</strong>
        <span>{{ entry.actor_login || t('adminUsers.auditSystem') }} · {{ entry.actor_role || '—' }}</span>
        <code :class="{ 'is-failed': entry.status_code >= 400 }">{{ entry.method }} {{ entry.status_code }}</code>
      </li>
    </ul>
  </AdminBlock>
</template>

<style scoped>
.audit {
  max-height: 440px;
  margin: 0;
  padding: 0;
  overflow: auto;
  list-style: none;
  scrollbar-width: thin;
}

.audit:focus-visible {
  outline: 2px solid var(--bm-blue-bright);
  outline-offset: 4px;
}

.audit li {
  display: grid;
  grid-template-columns: 150px minmax(0, 1fr) minmax(0, 190px) 92px;
  align-items: baseline;
  gap: 2px 16px;
  padding: 8px 12px 8px 0;
  font-size: 13px;
  line-height: 1.45;
}

.audit li + li {
  border-top: 1px solid var(--c-line);
}

.audit strong {
  color: var(--c-text);
  font-weight: 600;
  overflow-wrap: anywhere;
}

.audit time,
.audit span,
.audit code {
  color: var(--c-text-2);
}

.audit time {
  font-variant-numeric: tabular-nums;
}

.audit span {
  overflow-wrap: anywhere;
}

.audit code {
  font-family: var(--font-mono);
  font-size: 12px;
  text-align: right;
}

.audit code.is-failed {
  color: color-mix(in srgb, var(--bm-red) 75%, var(--c-text));
}

@container adm-feed (max-width: 720px) {
  .audit li {
    grid-template-columns: minmax(0, 1fr) auto;
  }

  .audit strong {
    grid-row: 1;
    grid-column: 1;
  }

  .audit code {
    grid-row: 1;
    grid-column: 2;
  }

  .audit span {
    grid-row: 2;
    grid-column: 1;
  }

  .audit time {
    grid-row: 2;
    grid-column: 2;
  }
}
</style>
