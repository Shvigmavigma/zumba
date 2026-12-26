<script setup>
// Every limit of the site's actions, by section. Only the changed ones are sent.
import { computed, onMounted, ref } from 'vue'
import { ChevronDown, RotateCcw } from 'lucide-vue-next'
import { useI18n } from 'vue-i18n'
import { api } from '../../api'
import { LIMIT_GROUPS, isValidAmount, limitGroup, parseLimit } from '../../rateLimits'
import AdminBlock from './AdminBlock.vue'
import SaveActions from './SaveActions.vue'
import { pinned } from '../../ui/motion/pin'

defineProps({ collapsed: { type: Boolean, default: false } })
const emit = defineEmits(['toggle'])
const { t, te } = useI18n()
const rows = ref([])
const query = ref('')
const opened = ref({})
const saving = ref(false)
const saved = ref(false)
const error = ref('')

const value = (row) => `${row.amount}/${row.unit}`
const limitText = (limit) => {
  const { amount, unit } = parseLimit(limit)
  return `${amount} ${t(`rateLimits.units.${unit}`)}`
}
const label = (row) => (te(`rateLimits.labels.${row.id}`) ? t(`rateLimits.labels.${row.id}`) : row.route || row.id)

const changedRows = computed(() => rows.value.filter((row) => value(row) !== row.limit))
const groups = computed(() => {
  const text = query.value.trim().toLowerCase()
  return LIMIT_GROUPS.map((key) => {
    const all = rows.value.filter((row) => limitGroup(row.id) === key)
    const title = t(`rateLimits.groups.${key}`)
    const shown = !text || title.toLowerCase().includes(text) ? all : all.filter((row) => `${label(row)} ${row.route}`.toLowerCase().includes(text))
    return { key, title, rows: shown, custom: all.filter((row) => value(row) !== row.default).length }
  }).filter((group) => group.rows.length)
})
const isOpen = (key) => Boolean(query.value.trim()) || opened.value[key] === true

function setRows(list) {
  rows.value = list.map((item) => ({ ...item, ...parseLimit(item.limit) }))
}

function reset(row) {
  Object.assign(row, parseLimit(row.default))
}

async function load() {
  try {
    setRows(await api('/app-settings/rate-limits'))
  } catch (err) {
    error.value = err.message
  }
}

async function save() {
  saved.value = false
  error.value = ''
  // A folded group hides its fields from the browser's own validation.
  const invalid = changedRows.value.find((row) => !isValidAmount(row.amount))
  if (invalid) {
    query.value = ''
    opened.value = { ...opened.value, [limitGroup(invalid.id)]: true }
    error.value = t('rateLimits.invalid', { name: label(invalid) })
    return
  }
  saving.value = true
  try {
    setRows(await api('/app-settings/rate-limits', {
      method: 'PATCH',
      body: { limits: Object.fromEntries(changedRows.value.map((row) => [row.id, value(row)])) }
    }))
    saved.value = true
  } catch (err) {
    error.value = err.message
  } finally {
    saving.value = false
  }
}

onMounted(load)
</script>

<template>
  <AdminBlock tag="form" novalidate :title="t('rateLimits.title')" :hint="t('rateLimits.hint')" :collapsed="collapsed" @toggle="emit('toggle')" @submit="save">
    <input v-model="query" class="ui-input" type="search" :placeholder="t('rateLimits.search')" :aria-label="t('rateLimits.search')" @keydown.enter.prevent />
    <p v-if="rows.length && !groups.length" class="adm-note">{{ t('rateLimits.empty') }}</p>
    <div v-flow class="adm-list">
      <section v-for="group in groups" :key="group.key" v-glide-height="isOpen(group.key)" class="limits">
        <h3>
          <button class="limits__toggle" type="button" :aria-expanded="isOpen(group.key)" :disabled="Boolean(query.trim())" @click="opened[group.key] = !opened[group.key]">
            <ChevronDown :size="16" aria-hidden="true" />
            <span>{{ group.title }}</span>
            <small>{{ group.rows.length }}<template v-if="group.custom"> · {{ t('rateLimits.changed', { count: group.custom }) }}</template></small>
          </button>
        </h3>
        <Transition name="ui-swap" v-bind="pinned">
        <ul v-if="isOpen(group.key)" v-flow class="adm-list limits__rows">
          <li v-for="row in group.rows" :key="row.id" class="adm-row adm-row--wrap">
            <div v-flow class="adm-row__text" :title="row.route">
              <strong>{{ label(row) }}</strong>
              <span v-if="value(row) !== row.default">{{ t('rateLimits.default', { limit: limitText(row.default) }) }}</span>
            </div>
            <div v-flow class="adm-row__end">
              <button v-if="value(row) !== row.default" class="ui-btn ui-btn--ghost ui-btn--icon" type="button" :title="t('rateLimits.reset')" :aria-label="`${t('rateLimits.reset')}: ${label(row)}`" @click="reset(row)"><RotateCcw :size="16" /></button>
              <input v-model.number="row.amount" class="ui-input limits__amount" type="number" min="1" max="10000" :aria-label="`${t('rateLimits.amount')}: ${label(row)}`" :aria-invalid="isValidAmount(row.amount) ? undefined : true" />
              <select v-model="row.unit" class="ui-select limits__unit" :disabled="row.id === 'avatar.daily'" :aria-label="`${t('rateLimits.period')}: ${label(row)}`">
                <option v-for="unit in ['minute', 'hour', 'day']" :key="unit" :value="unit">{{ t(`rateLimits.units.${unit}`) }}</option>
              </select>
            </div>
          </li>
        </ul>
        </Transition>
      </section>
    </div>
    <p v-if="error" class="ui-alert" role="alert">{{ error }}</p>
    <template #actions><SaveActions :saving="saving" :saved="saved && !changedRows.length" :disabled="!changedRows.length" /></template>
  </AdminBlock>
</template>

<style scoped>
.limits {
  position: relative;
  padding: 4px 0;
}

.limits__toggle {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
  min-height: 40px;
  padding: 0;
  border: 0;
  border-radius: var(--r-xs);
  background: transparent;
  color: inherit;
  font: inherit;
  text-align: left;
  cursor: pointer;
}

.limits__toggle:disabled {
  cursor: default;
}

.limits__toggle:focus-visible {
  outline: 2px solid var(--bm-blue-bright);
  outline-offset: 2px;
}

.limits__toggle svg {
  flex: 0 0 auto;
  color: var(--c-text-3);
}

.limits__toggle[aria-expanded='false'] svg {
  transform: rotate(-90deg);
}

.limits__toggle small {
  margin-left: auto;
  color: var(--c-text-2);
  font-size: 13px;
  font-weight: 500;
  font-variant-numeric: tabular-nums;
}

.limits__rows {
  padding: 4px 0 12px 24px;
}

.limits__amount {
  width: 88px;
  font-family: var(--font-mono);
  font-variant-numeric: tabular-nums;
  text-align: right;
}

.limits__unit {
  width: 132px;
}

@media (max-width: 560px) {
  .limits__rows {
    padding-left: 0;
  }
}

@media (pointer: coarse) {
  .limits__toggle {
    min-height: 44px;
  }
}
</style>
