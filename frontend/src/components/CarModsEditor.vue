<script setup>
// The Assetto Corsa mod behind each car: its content folder. entry_list.ini is
// built from this; an admin keeps it up to date.
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { AlertTriangle, Car, Check, ChevronDown, Plus, Save, Trash2 } from 'lucide-vue-next'
import { api } from '../api'
import { updateRaceAssetsCache } from '../raceDisplay'
import EmptyState from '../ui/EmptyState.vue'

const { t } = useI18n()
const rows = ref([])
const knownCars = ref([])
const loading = ref(true)
const loaded = ref(false)
const saving = ref(false)
const error = ref('')
const saved = ref(false)
const isCollapsed = ref(false)
let nextKey = 0

const duplicate = computed(() => {
  const seen = new Set()
  for (const row of rows.value) {
    const name = row.name.trim().toLowerCase()
    if (name && seen.has(name)) return row.name.trim()
    seen.add(name)
  }
  return ''
})
const complete = computed(() => rows.value.every((row) => row.name.trim() && row.folder.trim()))

function fill(config) {
  rows.value = Object.entries(config.ac_car_mods || {}).map(([name, mod]) => ({ key: nextKey++, name, folder: mod.folder || '' }))
  knownCars.value = [...new Set((config.games?.AC?.classes || []).flatMap((item) => item.cars || []))]
}

async function load() {
  try {
    fill(await api('/race-assets'))
    loaded.value = true
  } catch (err) {
    error.value = err.message
  } finally {
    loading.value = false
  }
}

function add() {
  saved.value = false
  rows.value = [...rows.value, { key: nextKey++, name: '', folder: '' }]
}

function remove(key) {
  saved.value = false
  rows.value = rows.value.filter((row) => row.key !== key)
}

async function save() {
  if (!complete.value || duplicate.value) return
  saving.value = true
  saved.value = false
  error.value = ''
  try {
    const config = await api('/race-assets/ac-car-mods', {
      method: 'PUT',
      body: { ac_car_mods: Object.fromEntries(rows.value.map((row) => [row.name.trim(), { folder: row.folder.trim() }])) }
    })
    fill(config)
    updateRaceAssetsCache(config)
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
  <form class="admin-settings-card card" :class="{ 'is-collapsed': isCollapsed }" @submit.prevent="save" @input="saved = false">
    <div class="admin-zone-head car-mods__head">
      <h2>{{ t('adminUsers.carMods.title') }}</h2>
      <p class="muted">{{ t('adminUsers.carMods.lead') }}</p>
      <button class="icon-button admin-zone-toggle" type="button" :aria-expanded="!isCollapsed" :aria-label="isCollapsed ? t('adminUsers.expandZone') : t('adminUsers.collapseZone')" :title="isCollapsed ? t('adminUsers.expandZone') : t('adminUsers.collapseZone')" @click="isCollapsed = !isCollapsed">
        <ChevronDown :size="18" />
      </button>
    </div>
    <div class="car-mods">

      <Transition name="ui-fade"><p v-if="error" class="ui-alert" role="alert"><AlertTriangle :size="18" />{{ error }}</p></Transition>
      <Transition name="ui-fade"><p v-if="duplicate" class="ui-alert" role="alert"><AlertTriangle :size="18" />{{ t('adminUsers.carMods.duplicate', { name: duplicate }) }}</p></Transition>
      <Transition name="ui-fade"><p v-if="saved" class="ui-alert ui-alert--success" role="status"><Check :size="18" />{{ t('common.saved') }}</p></Transition>

      <EmptyState v-if="loading" loading :title="t('ui.common.loading')" />
      <template v-else-if="loaded">
        <EmptyState v-if="!rows.length" :icon="Car" :title="t('adminUsers.carMods.empty')" />
        <TransitionGroup tag="div" name="ui-list" class="car-mods__list">
          <div v-for="row in rows" :key="row.key" class="car-mods__row">
            <label>
              <span class="ui-label">{{ t('adminUsers.carMods.name') }}</span>
              <input v-model="row.name" class="ui-input" list="car-mods-known" maxlength="160" required />
            </label>
            <label>
              <span class="ui-label">{{ t('adminUsers.carMods.folder') }}</span>
              <input v-model="row.folder" class="ui-input ui-mono" maxlength="160" required placeholder="lmgt3_bmw_m4_gt3" />
            </label>
            <button class="ui-btn ui-btn--ghost ui-btn--icon" type="button" :title="t('common.delete')" :aria-label="`${t('common.delete')}: ${row.name}`" @click="remove(row.key)">
              <Trash2 :size="16" />
            </button>
          </div>
        </TransitionGroup>
        <datalist id="car-mods-known">
          <option v-for="car in knownCars" :key="car" :value="car" />
        </datalist>
        <div class="car-mods__actions">
          <button class="ui-btn ui-btn--outline ui-btn--sm" type="button" @click="add"><Plus :size="15" />{{ t('adminUsers.carMods.add') }}</button>
          <button class="ui-btn ui-btn--primary ui-btn--sm" type="submit" :disabled="saving || Boolean(duplicate)"><Save :size="15" />{{ saving ? t('common.saving') : t('common.save') }}</button>
        </div>
      </template>
    </div>
  </form>
</template>

<style scoped>
.car-mods__head {
  grid-column: 1 / -1;
}

.car-mods {
  grid-column: 1 / -1;
  display: grid;
  gap: 12px;
}

.car-mods__list {
  position: relative;
  display: grid;
  gap: 8px;
}

.car-mods__list:empty {
  display: none;
}

.car-mods__list > .ui-list-leave-active {
  inset-inline: 0;
}

.car-mods__row {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr)) auto;
  align-items: end;
  gap: 12px;
  padding: 16px;
  border: 1px solid var(--c-line);
  border-radius: var(--r-lg);
  background: var(--c-surface);
}

.car-mods__row label {
  display: grid;
  gap: 4px;
  min-width: 0;
}

.car-mods__row .ui-input {
  width: 100%;
}

.car-mods__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

@media (max-width: 720px) {
  .car-mods__row {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
