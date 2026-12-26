<script setup>
// The Assetto Corsa mod behind each car: its content folder. entry_list.ini is
// built from this. The cars and their classes come from the race catalogue, so
// a car without a folder is seen here before the export stops on it.
import { computed, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { AlertTriangle, Car, Trash2 } from 'lucide-vue-next'
import { api } from '../api'
import { foldName, isOwnFolder, modGroups } from '../raceAssetsDraft'
import { updateRaceAssetsCache } from '../raceDisplay'
import EmptyState from '../ui/EmptyState.vue'
import { pinned } from '../ui/motion/pin'
import AdminBlock from './admin/AdminBlock.vue'
import ClassPicker from './admin/ClassPicker.vue'
import SaveActions from './admin/SaveActions.vue'

const OTHERS = 'others'

const props = defineProps({
  /** The catalogue as it was last saved in the block above: { config, renames }. */
  catalogue: { type: Object, default: null }
})

const { t } = useI18n()
const groups = ref({ classes: [], others: [] })
/** Folders by the car's name in lower case: a car in two classes has one folder. */
const folders = ref({})
const savedFolders = ref({})
const chosen = ref('')
const loading = ref(true)
const loaded = ref(false)
const saving = ref(false)
const saved = ref(false)
const error = ref('')
const isCollapsed = ref(false)

const folderOf = (name) => (folders.value[foldName(name)] || '').trim()
const isReady = (name) => Boolean(folderOf(name)) || isOwnFolder(name)

const items = computed(() => [
  ...groups.value.classes.map((item) => {
    const ready = item.cars.filter(isReady).length
    return { key: `class:${foldName(item.name)}`, name: item.name, cars: item.cars, meta: `${ready}/${item.cars.length}`, metaLabel: t('adminUsers.carMods.ready', { count: ready, total: item.cars.length }), warn: ready < item.cars.length }
  }),
  ...(groups.value.others.length ? [{ key: OTHERS, name: t('adminUsers.carMods.others'), cars: groups.value.others, meta: groups.value.others.length }] : [])
])
const active = computed(() => items.value.find((item) => item.key === chosen.value) || items.value[0] || null)
const cars = computed(() => [...new Map(groups.value.classes.flatMap((item) => item.cars).map((name) => [foldName(name), name])).values()])
const missing = computed(() => cars.value.filter((name) => !isReady(name)).length)
const dirty = computed(() => [...new Set([...Object.keys(folders.value), ...Object.keys(savedFolders.value)])]
  .some((key) => (folders.value[key] || '').trim() !== (savedFolders.value[key] || '')))

function fill(config, keepEdits = false) {
  const next = Object.fromEntries(Object.entries(config.ac_car_mods || {}).map(([name, mod]) => [foldName(name), mod.folder || '']))
  const edits = keepEdits
    ? Object.fromEntries(Object.entries(folders.value).filter(([key, folder]) => folder.trim() !== (savedFolders.value[key] || '')))
    : {}
  groups.value = modGroups(config)
  folders.value = { ...next, ...edits }
  savedFolders.value = next
}

async function load() {
  error.value = ''
  try {
    fill(await api('/race-assets'))
    loaded.value = true
  } catch (err) {
    error.value = err.message
  } finally {
    loading.value = false
  }
}

async function save() {
  if (!dirty.value) return
  saving.value = true
  saved.value = false
  error.value = ''
  try {
    const names = [...cars.value, ...groups.value.others].filter(folderOf)
    const config = await api('/race-assets/ac-car-mods', {
      method: 'PUT',
      body: { ac_car_mods: Object.fromEntries(names.map((name) => [name, { folder: folderOf(name) }])) }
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

function removeOther(name) {
  saved.value = false
  delete folders.value[foldName(name)]
  groups.value.others = groups.value.others.filter((item) => item !== name)
}

watch(() => props.catalogue, (update) => {
  if (!update || !loaded.value) return
  // A folder typed in but not saved yet follows its car too.
  for (const { from, to } of update.renames) {
    const folder = folderOf(from)
    if (folder && folder !== (savedFolders.value[foldName(from)] || '')) {
      folders.value[foldName(to)] = folder
      folders.value[foldName(from)] = savedFolders.value[foldName(from)] || ''
    }
  }
  fill(update.config, true)
})
onMounted(load)
</script>

<template>
  <AdminBlock tag="form" :title="t('adminUsers.carMods.title')" :hint="t('adminUsers.carMods.lead')" :collapsed="isCollapsed" @toggle="isCollapsed = !isCollapsed" @submit="save" @input="saved = false">
    <p v-if="error" class="ui-alert" role="alert"><AlertTriangle :size="18" />{{ error }}</p>
    <Transition name="ui-swap" v-bind="pinned"><EmptyState v-if="loading" loading :title="t('ui.common.loading')" /></Transition>
    <template v-if="!loading && loaded">
      <EmptyState v-if="!active" :icon="Car" :title="t('adminUsers.carMods.empty')" :text="t('adminUsers.carMods.emptyHint')" />
      <template v-else>
        <p v-if="cars.length" class="adm-note" role="status">{{ missing ? t('adminUsers.carMods.missing', { count: missing, total: cars.length }) : t('adminUsers.carMods.complete') }}</p>
        <div class="adm-split">
          <ClassPicker :model-value="active.key" :items="items" :label="t('adminUsers.raceAssets.classesAria')" @update:model-value="chosen = $event" />
          <Transition name="ui-swap" v-bind="pinned">
          <section v-flow :key="active.key" class="car-mods">
            <p v-if="active.key === OTHERS" class="adm-note car-mods__about">{{ t('adminUsers.carMods.othersHint') }}</p>
            <div class="car-mods__row car-mods__names" aria-hidden="true">
              <span>{{ t('adminUsers.carMods.name') }}</span>
              <span>{{ t('adminUsers.carMods.folder') }}</span>
            </div>
            <ul v-flow class="car-mods__rows">
              <li v-for="name in active.cars" :key="name" class="car-mods__row" :class="{ 'has-action': active.key === OTHERS }">
                <span class="car-mods__name">{{ name }}</span>
                <input v-model="folders[foldName(name)]" class="ui-input ui-mono" :class="{ 'is-missing': !isReady(name) }" maxlength="160" spellcheck="false" autocapitalize="off" :aria-label="`${t('adminUsers.carMods.folder')}: ${name}`" :placeholder="isOwnFolder(name) ? name : t('adminUsers.carMods.none')" :title="isOwnFolder(name) ? t('adminUsers.carMods.ownFolder') : undefined" />
                <button v-if="active.key === OTHERS" class="ui-btn ui-btn--ghost ui-btn--icon" type="button" :title="t('common.delete')" :aria-label="`${t('common.delete')}: ${name}`" @click="removeOther(name)"><Trash2 :size="16" /></button>
              </li>
            </ul>
          </section>
          </Transition>
        </div>
      </template>
    </template>
    <template v-if="loaded" #actions><SaveActions :saving="saving" :saved="saved && !dirty" :disabled="!dirty" /></template>
  </AdminBlock>
</template>

<style scoped>
.car-mods {
  min-width: 0;
}

.car-mods__about {
  max-width: 68ch;
  margin-bottom: 12px;
}

.car-mods__rows {
  margin: 0;
  padding: 0;
  list-style: none;
}

.car-mods__row {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  align-items: center;
  gap: 16px;
  padding: 6px 0;
}

.car-mods__row.has-action {
  grid-template-columns: repeat(2, minmax(0, 1fr)) 40px;
}

.car-mods__rows > .car-mods__row {
  border-top: 1px solid var(--c-line);
}

.car-mods__names {
  color: var(--c-text-2);
  font-size: 13px;
  font-weight: 550;
}

.car-mods__name {
  color: var(--c-text);
  font-size: 14px;
  font-weight: 550;
  overflow-wrap: anywhere;
}

.car-mods__row .is-missing {
  border-color: color-mix(in srgb, var(--bm-amber) 45%, transparent);
}

@container adm-feed (max-width: 560px) {
  .car-mods__names {
    display: none;
  }

  .car-mods__row,
  .car-mods__row.has-action {
    grid-template-columns: minmax(0, 1fr) auto;
    gap: 6px 8px;
    padding: 12px 0;
  }

  .car-mods__row > .ui-input {
    grid-row: 2;
    grid-column: 1 / -1;
  }
}
</style>
