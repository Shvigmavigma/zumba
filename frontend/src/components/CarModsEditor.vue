<script setup>
// The Assetto Corsa mod behind each car: its content folder. entry_list.ini is
// built from this; an admin keeps it up to date.
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { AlertTriangle, Car, Plus, Trash2 } from 'lucide-vue-next'
import { api } from '../api'
import { updateRaceAssetsCache } from '../raceDisplay'
import EmptyState from '../ui/EmptyState.vue'
import AdminBlock from './admin/AdminBlock.vue'
import SaveActions from './admin/SaveActions.vue'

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
  <AdminBlock tag="form" :title="t('adminUsers.carMods.title')" :hint="t('adminUsers.carMods.lead')" :collapsed="isCollapsed" @toggle="isCollapsed = !isCollapsed" @submit="save" @input="saved = false">
    <p v-if="error" class="ui-alert" role="alert"><AlertTriangle :size="18" />{{ error }}</p>
    <EmptyState v-if="loading" loading :title="t('ui.common.loading')" />
    <template v-else-if="loaded">
      <EmptyState v-if="!rows.length" :icon="Car" :title="t('adminUsers.carMods.empty')" />
      <div v-else class="car-mods">
        <div class="car-mods__row car-mods__names" aria-hidden="true">
          <span>{{ t('adminUsers.carMods.name') }}</span>
          <span>{{ t('adminUsers.carMods.folder') }}</span>
        </div>
        <div v-for="row in rows" :key="row.key" class="car-mods__row">
          <input v-model="row.name" class="ui-input" list="car-mods-known" maxlength="160" required :aria-label="t('adminUsers.carMods.name')" />
          <input v-model="row.folder" class="ui-input ui-mono" maxlength="160" required placeholder="lmgt3_bmw_m4_gt3" :aria-label="`${t('adminUsers.carMods.folder')}: ${row.name}`" />
          <button class="ui-btn ui-btn--ghost ui-btn--icon" type="button" :title="t('common.delete')" :aria-label="`${t('common.delete')}: ${row.name}`" @click="remove(row.key)"><Trash2 :size="16" /></button>
        </div>
      </div>
      <datalist id="car-mods-known">
        <option v-for="car in knownCars" :key="car" :value="car" />
      </datalist>
      <p v-if="duplicate" class="ui-alert" role="alert"><AlertTriangle :size="18" />{{ t('adminUsers.carMods.duplicate', { name: duplicate }) }}</p>
      <div class="adm-actions"><button class="ui-btn ui-btn--sm" type="button" @click="add"><Plus :size="15" />{{ t('adminUsers.carMods.add') }}</button></div>
    </template>
    <template v-if="loaded" #actions><SaveActions :saving="saving" :saved="saved" :disabled="Boolean(duplicate)" /></template>
  </AdminBlock>
</template>

<style scoped>
.car-mods {
  display: grid;
  gap: 8px;
}

.car-mods__row {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr)) 44px;
  align-items: center;
  gap: 8px;
}

.car-mods__names {
  color: var(--c-text-2);
  font-size: 13px;
  font-weight: 550;
}

@container adm-feed (max-width: 560px) {
  .car-mods {
    gap: 0;
  }

  .car-mods__names {
    display: none;
  }

  .car-mods__row {
    grid-template-columns: minmax(0, 1fr) 44px;
    padding: 12px 0;
  }

  .car-mods__row + .car-mods__row:not(:nth-child(2)) {
    border-top: 1px solid var(--c-line);
  }

  .car-mods__row > :nth-child(2) {
    grid-row: 2;
    grid-column: 1 / -1;
  }
}
</style>
