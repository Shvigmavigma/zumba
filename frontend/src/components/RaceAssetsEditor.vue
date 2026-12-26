<script setup>
// The race catalogue: tracks, classes with their cars, and ACC model numbers of
// each game. Everything is edited in its row and saved at once; only a track's
// picture is saved the moment it is picked.
import { computed, nextTick, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { ArrowDown, ArrowUp, Car, Flag, GripVertical, ImagePlus, LoaderCircle, Plus, Trash2, Undo2 } from 'lucide-vue-next'
import { api } from '../api'
import {
  RACE_ASSET_GAMES, MAX_CAR_MODEL_ID, carRenames, draftFromConfig, draftSnapshot, findProblem, foldName,
  modsAfterRenames, moveItem, newCar, newClass, newModel, newTrack, payloadFromDraft, splitNames
} from '../raceAssetsDraft'
import { updateRaceAssetsCache } from '../raceDisplay'
import EmptyState from '../ui/EmptyState.vue'
import { prefersReducedMotion } from '../ui/motion/env'
import { pinned } from '../ui/motion/pin'
import SegmentedControl from '../ui/SegmentedControl.vue'
import AdminBlock from './admin/AdminBlock.vue'
import ClassPicker from './admin/ClassPicker.vue'
import SaveActions from './admin/SaveActions.vue'
import { useRowOrder } from './admin/useRowOrder'

const { t } = useI18n()
const emit = defineEmits(['error', 'saved'])

const root = ref(null)
const draft = ref(null)
const savedSnapshot = ref('')
const loading = ref(true)
const saving = ref(false)
const saved = ref(false)
const isCollapsed = ref(false)
const game = ref('ACC')
const chosenView = ref('tracks')
const chosenClass = ref({})
const search = ref('')
const problem = ref(null)
const uploading = ref(new Set())
let lastConfig = null

const gameOptions = RACE_ASSET_GAMES.map((value) => ({ value, label: value }))
const current = computed(() => draft.value.games[game.value])
const view = computed({
  get: () => (chosenView.value === 'models' && game.value !== 'ACC' ? 'tracks' : chosenView.value),
  set: (value) => {
    chosenView.value = value
    search.value = ''
  }
})
const views = computed(() => [
  { value: 'tracks', label: t('adminUsers.raceAssets.tracks'), count: current.value.tracks.length },
  { value: 'cars', label: t('adminUsers.raceAssets.cars'), count: current.value.classes.reduce((sum, item) => sum + item.cars.length, 0) },
  ...(game.value === 'ACC' ? [{ value: 'models', label: t('adminUsers.raceAssets.models'), count: draft.value.models.length }] : [])
])
const classItems = computed(() => current.value.classes.map((item) => ({ key: item.key, name: item.name.trim() || t('adminUsers.raceAssets.unnamedClass'), meta: item.cars.length })))
const activeClass = computed(() => current.value.classes.find((item) => item.key === chosenClass.value[game.value]) || current.value.classes[0] || null)
const classIndex = computed(() => current.value.classes.indexOf(activeClass.value))
const dirty = computed(() => Boolean(draft.value) && draftSnapshot(draft.value) !== savedSnapshot.value)

const query = computed(() => foldName(search.value))
const shownTracks = computed(() => current.value.tracks
  .map((row, index) => ({ row, index }))
  .filter(({ row }) => !query.value || foldName(row.name).includes(query.value)))
const shownModels = computed(() => draft.value.models.filter((row) => !query.value || foldName(`${row.id} ${row.name}`).includes(query.value)))

const { dragging, start: startDrag, onKey: onHandleKey } = useRowOrder((from, to) => {
  current.value.tracks = moveItem(current.value.tracks, from, to)
})

function fill(config) {
  // The same class stays open after a save, though its row is a new one.
  const open = draft.value
    ? Object.fromEntries(RACE_ASSET_GAMES.map((name) => [name, draft.value.games[name].classes.find((item) => item.key === chosenClass.value[name])?.name]))
    : {}
  lastConfig = config
  draft.value = draftFromConfig(config)
  savedSnapshot.value = draftSnapshot(draft.value)
  chosenClass.value = Object.fromEntries(RACE_ASSET_GAMES.map((name) => [name, draft.value.games[name].classes.find((item) => foldName(item.name) === foldName(open[name]))?.key ?? null]))
  problem.value = null
}

async function load() {
  try {
    fill(await api('/race-assets'))
  } catch (err) {
    emit('error', err.message)
  } finally {
    loading.value = false
  }
}

function reset() {
  fill(lastConfig)
  emit('error', '')
}

async function focusField(key, field = 'name') {
  await nextTick()
  const input = root.value?.querySelector(`[data-field="${key}-${field}"]`)
  input?.focus({ preventScroll: true })
  input?.scrollIntoView({ block: 'center', behavior: prefersReducedMotion() ? 'auto' : 'smooth' })
}

function addTrack() {
  search.value = ''
  const row = newTrack()
  current.value.tracks.push(row)
  focusField(row.key)
}

function addClass() {
  const item = newClass()
  current.value.classes.push(item)
  chosenClass.value[game.value] = item.key
  focusField(item.key, 'class')
}

function addCar() {
  const row = newCar()
  activeClass.value.cars.push(row)
  focusField(row.key)
}

function addModel() {
  search.value = ''
  const row = newModel()
  draft.value.models.push(row)
  focusField(row.key, 'id')
}

function remove(list, row) {
  list.splice(list.indexOf(row), 1)
}

function removeClass() {
  const list = current.value.classes
  const index = classIndex.value
  list.splice(index, 1)
  chosenClass.value[game.value] = (list[index] || list[index - 1])?.key ?? null
}

function moveClass(by) {
  chosenClass.value[game.value] = activeClass.value.key
  current.value.classes = moveItem(current.value.classes, classIndex.value, classIndex.value + by)
}

/** A list pasted into a name field becomes a row per line. */
function pasteNames(event, list, row, create) {
  const names = splitNames(event.clipboardData?.getData('text'))
  if (names.length < 2) return
  event.preventDefault()
  search.value = ''
  const index = list.indexOf(row)
  const rows = names.map((name) => create(name))
  if (!row.name.trim() && !row.savedName) list.splice(index, 1, ...rows)
  else list.splice(index + 1, 0, ...rows)
  focusField(rows.at(-1).key)
}

function isWrong(key, field) {
  return problem.value?.key === key && problem.value.field === field || undefined
}

async function showProblem(found) {
  problem.value = found
  isCollapsed.value = false
  search.value = ''
  game.value = found.game
  view.value = found.view
  if (found.classKey) chosenClass.value[found.game] = found.classKey
  emit('error', t(`adminUsers.raceAssets.problems.${found.code}`, { game: found.game, name: found.name || '…', max: MAX_CAR_MODEL_ID }))
  await focusField(found.key, found.field)
}

async function save() {
  saved.value = false
  const found = findProblem(draft.value)
  if (found) return showProblem(found)
  problem.value = null
  saving.value = true
  emit('error', '')
  try {
    const body = payloadFromDraft(draft.value)
    const renames = carRenames(draft.value)
    if (renames.length) {
      // The folders are saved by a block of their own, so the ones loaded here may be old.
      const mods = modsAfterRenames(draft.value, (await api('/race-assets')).ac_car_mods)
      if (mods) body.ac_car_mods = mods
    }
    const config = await api('/race-assets', { method: 'PATCH', body })
    fill(config)
    updateRaceAssetsCache(config)
    emit('saved', { config, renames })
    saved.value = true
  } catch (err) {
    emit('error', err.message)
  } finally {
    saving.value = false
  }
}

async function pickImage(event, row) {
  const file = event.target.files?.[0]
  event.target.value = ''
  if (!file) return
  const track = row.savedName
  const imageGame = game.value
  uploading.value.add(row.key)
  emit('error', '')
  try {
    const body = new FormData()
    body.append('game', imageGame)
    body.append('track', track)
    body.append('file', file, file.name)
    const config = await api('/race-assets/track-image', { method: 'POST', body })
    updateRaceAssetsCache(config)
    // The rest of the answer would undo what is being edited.
    const image = config.games?.[imageGame]?.track_images?.[track] || ''
    if (lastConfig.games?.[imageGame]) lastConfig.games[imageGame].track_images = { ...lastConfig.games[imageGame].track_images, [track]: image }
    const live = draft.value.games[imageGame].tracks.find((item) => item.savedName === track)
    if (live) live.image = image
  } catch (err) {
    emit('error', err.message)
  } finally {
    uploading.value.delete(row.key)
  }
}

onMounted(load)
</script>

<template>
  <AdminBlock :class="{ 'race-assets--dirty': dirty }" tag="form" novalidate :title="t('adminUsers.raceAssetsTitle')" :hint="t('adminUsers.raceAssetsHint')" :collapsed="isCollapsed" @toggle="isCollapsed = !isCollapsed" @submit="save" @input="saved = false; problem = null">
    <Transition name="ui-swap" v-bind="pinned">
    <EmptyState v-if="loading" class="race-assets__loading" loading :title="t('ui.common.loading')" />
    <EmptyState v-else-if="!draft" :title="t('adminUsers.raceAssets.loadFailed')"><button class="ui-btn" type="button" @click="load">{{ t('adminUsers.raceAssets.retry') }}</button></EmptyState>
    <div v-else ref="root" v-flow class="race-assets">
      <div class="race-assets__bar">
        <SegmentedControl v-model="game" :options="gameOptions" size="sm" :aria-label="t('fields.game')" @update:model-value="search = ''" />
        <SegmentedControl v-model="view" class="race-assets__views" :options="views" navigation-style :aria-label="t('adminUsers.raceAssets.viewsAria')" />
      </div>

      <Transition name="ui-swap" v-bind="pinned">
      <div :key="`${game}-${view}`" v-flow="!query" class="race-assets__view">
      <template v-if="view === 'tracks'">
        <div v-flow class="race-assets__tools">
          <input v-if="current.tracks.length > 8" v-model="search" class="ui-input race-assets__search" type="search" :placeholder="t('adminUsers.raceAssets.searchTrack')" :aria-label="t('adminUsers.raceAssets.searchTrack')" @keydown.enter.prevent />
          <button class="ui-btn ui-btn--sm" type="button" @click="addTrack"><Plus :size="15" />{{ t('adminUsers.raceAssets.addTrack') }}</button>
        </div>
        <EmptyState v-if="!current.tracks.length" :icon="Flag" :title="t('adminUsers.raceAssets.noTracks', { game })" :text="t('adminUsers.raceAssets.pasteHint')" />
        <template v-else>
          <div class="race-assets__track race-assets__names" aria-hidden="true">
            <span></span><span></span><span>{{ t('adminUsers.raceAssets.trackName') }}</span><span class="race-assets__lap">{{ t('adminUsers.raceAssets.lap') }}</span><span></span>
          </div>
          <ul v-flow="!query" class="race-assets__rows" data-rows>
            <li v-for="{ row, index } in shownTracks" :key="row.key" class="race-assets__track" :class="{ 'is-dragged': dragging === index }" :data-row="index">
              <button class="race-assets__grip" type="button" :disabled="Boolean(query)" :title="t('adminUsers.raceAssets.move')" :aria-label="`${t('adminUsers.raceAssets.move')}: ${row.name}`" @pointerdown="startDrag($event, index)" @keydown="onHandleKey($event, index, current.tracks.length)"><GripVertical :size="16" /></button>
              <label class="race-assets__photo" :class="{ 'is-empty': !row.image, 'is-off': !row.savedName }" :title="row.savedName ? t('adminUsers.raceAssets.changePhoto') : t('adminUsers.raceAssets.photoAfterSave')">
                <input class="ui-sr" type="file" accept="image/png,image/jpeg,image/webp,image/gif" :disabled="!row.savedName || uploading.has(row.key)" :aria-label="`${t('adminUsers.raceAssets.changePhoto')}: ${row.name}`" @change="pickImage($event, row)" />
                <img v-if="row.image" :src="row.image" alt="" loading="lazy" decoding="async" />
                <span class="race-assets__photo-over" :class="{ 'is-on': uploading.has(row.key) }" aria-hidden="true"><LoaderCircle v-if="uploading.has(row.key)" class="race-assets__spin" :size="18" /><ImagePlus v-else :size="18" /></span>
              </label>
              <input v-model="row.name" class="ui-input adm-cell" maxlength="160" :data-field="`${row.key}-name`" :aria-label="t('adminUsers.raceAssets.trackName')" :aria-invalid="isWrong(row.key, 'name')" :placeholder="t('adminUsers.raceAssets.trackName')" @keydown.enter.prevent="addTrack" @paste="pasteNames($event, current.tracks, row, newTrack)" />
              <input v-model="row.lap" class="ui-input ui-mono adm-cell race-assets__lap" inputmode="decimal" :data-field="`${row.key}-lap`" :aria-label="`${t('adminUsers.raceAssets.lap')}: ${row.name}`" :aria-invalid="isWrong(row.key, 'lap')" placeholder="0:00.000" />
              <button class="ui-btn ui-btn--ghost ui-btn--icon" type="button" :title="t('common.delete')" :aria-label="`${t('common.delete')}: ${row.name}`" @click="remove(current.tracks, row)"><Trash2 :size="16" /></button>
            </li>
          </ul>
          <p v-if="!shownTracks.length" class="adm-note">{{ t('adminUsers.raceAssets.nothingFound') }}</p>
          <p class="adm-note">{{ t('adminUsers.raceAssets.tracksHint') }}</p>
        </template>
      </template>

      <template v-else-if="view === 'cars'">
        <EmptyState v-if="!activeClass" :icon="Car" :title="t('adminUsers.raceAssets.noClasses', { game })"><button class="ui-btn" type="button" @click="addClass"><Plus :size="16" />{{ t('adminUsers.raceAssets.addClass') }}</button></EmptyState>
        <div v-else class="adm-split">
          <ClassPicker :model-value="activeClass.key" :items="classItems" :label="t('adminUsers.raceAssets.classesAria')" @update:model-value="chosenClass[game] = $event">
            <div><button class="ui-btn ui-btn--sm" type="button" @click="addClass"><Plus :size="15" />{{ t('adminUsers.raceAssets.addClass') }}</button></div>
          </ClassPicker>
          <Transition name="ui-swap" v-bind="pinned">
          <section v-flow :key="activeClass.key" class="adm-part">
            <div class="race-assets__class">
              <label class="adm-field"><span>{{ t('adminUsers.raceAssets.className') }}</span><input v-model="activeClass.name" class="ui-input" maxlength="50" :data-field="`${activeClass.key}-class`" :aria-invalid="isWrong(activeClass.key, 'class')" @keydown.enter.prevent /></label>
              <div class="adm-actions">
                <button class="ui-btn ui-btn--ghost ui-btn--icon" type="button" :disabled="classIndex === 0" :title="t('adminUsers.raceAssets.classUp')" :aria-label="t('adminUsers.raceAssets.classUp')" @click="moveClass(-1)"><ArrowUp :size="16" /></button>
                <button class="ui-btn ui-btn--ghost ui-btn--icon" type="button" :disabled="classIndex === current.classes.length - 1" :title="t('adminUsers.raceAssets.classDown')" :aria-label="t('adminUsers.raceAssets.classDown')" @click="moveClass(1)"><ArrowDown :size="16" /></button>
                <button class="ui-btn ui-btn--ghost ui-btn--icon" type="button" :title="t('adminUsers.raceAssets.removeClass')" :aria-label="`${t('adminUsers.raceAssets.removeClass')}: ${activeClass.name}`" @click="removeClass"><Trash2 :size="16" /></button>
              </div>
            </div>
            <ul v-if="activeClass.cars.length" v-flow class="race-assets__grid">
              <li v-for="row in activeClass.cars" :key="row.key">
                <input v-model="row.name" class="ui-input adm-cell" maxlength="160" :data-field="`${row.key}-name`" :aria-label="t('adminUsers.raceAssets.carName')" :aria-invalid="isWrong(row.key, 'name')" :placeholder="t('adminUsers.raceAssets.carName')" :title="row.name" @keydown.enter.prevent="addCar" @paste="pasteNames($event, activeClass.cars, row, newCar)" />
                <button class="ui-btn ui-btn--ghost ui-btn--icon" type="button" :title="t('common.delete')" :aria-label="`${t('common.delete')}: ${row.name}`" @click="remove(activeClass.cars, row)"><Trash2 :size="16" /></button>
              </li>
            </ul>
            <div class="race-assets__tools">
              <button class="ui-btn ui-btn--sm" type="button" @click="addCar"><Plus :size="15" />{{ t('adminUsers.raceAssets.addCar') }}</button>
              <p class="adm-note">{{ t('adminUsers.raceAssets.pasteHint') }}</p>
            </div>
          </section>
          </Transition>
        </div>
      </template>

      <template v-else>
        <p class="adm-note race-assets__about">{{ t('adminUsers.raceAssets.modelsHint') }}</p>
        <div class="race-assets__tools">
          <input v-model="search" class="ui-input race-assets__search" type="search" :placeholder="t('adminUsers.raceAssets.searchModel')" :aria-label="t('adminUsers.raceAssets.searchModel')" @keydown.enter.prevent />
          <button class="ui-btn ui-btn--sm" type="button" @click="addModel"><Plus :size="15" />{{ t('adminUsers.raceAssets.addModel') }}</button>
        </div>
        <ul v-flow="!query" class="race-assets__grid race-assets__grid--models">
          <li v-for="row in shownModels" :key="row.key">
            <input v-model="row.id" class="ui-input ui-mono adm-cell" inputmode="numeric" maxlength="3" :data-field="`${row.key}-id`" :aria-label="`ID: ${row.name}`" :aria-invalid="isWrong(row.key, 'id')" placeholder="ID" @keydown.enter.prevent />
            <input v-model="row.name" class="ui-input adm-cell" maxlength="160" :data-field="`${row.key}-name`" :aria-label="t('adminUsers.raceAssets.carName')" :aria-invalid="isWrong(row.key, 'name')" :placeholder="t('adminUsers.raceAssets.carName')" :title="row.name" @keydown.enter.prevent="addModel" />
            <button class="ui-btn ui-btn--ghost ui-btn--icon" type="button" :title="t('common.delete')" :aria-label="`${t('common.delete')}: ${row.name || row.id}`" @click="remove(draft.models, row)"><Trash2 :size="16" /></button>
          </li>
        </ul>
        <p v-if="!shownModels.length" class="adm-note">{{ t('adminUsers.raceAssets.nothingFound') }}</p>
      </template>
      </div>
      </Transition>
    </div>
    </Transition>
    <template v-if="draft" #actions>
      <SaveActions :saving="saving" :saved="saved && !dirty" :disabled="!dirty" />
      <template v-if="dirty && !saving">
        <button class="ui-btn ui-btn--ghost" type="button" @click="reset"><Undo2 :size="16" />{{ t('adminUsers.raceAssets.reset') }}</button>
        <span class="adm-note race-assets__unsaved" role="status">{{ t('adminUsers.raceAssets.unsaved') }}</span>
      </template>
    </template>
  </AdminBlock>
</template>

<style scoped>
/* The next blocks wait under the fold until the lists come, instead of jumping there. */
.race-assets__loading {
  min-height: 80vh;
}

.race-assets,
.race-assets__view {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 16px;
  min-width: 0;
}

.race-assets__bar,
.race-assets__tools {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 12px 20px;
}

.race-assets__tools {
  gap: 12px;
}

.race-assets__search {
  flex: 0 1 280px;
}

.race-assets__about {
  max-width: 68ch;
}

.race-assets__rows,
.race-assets__grid {
  margin: 0;
  padding: 0;
  list-style: none;
}

/* ---------- Tracks ---------- */
.race-assets__track {
  display: grid;
  grid-template-columns: 24px 80px minmax(0, 1fr) 132px 40px;
  align-items: center;
  gap: 12px;
  padding: 6px 0;
}

/* A lap stays within sight of its track. */
.race-assets__rows,
.race-assets__names {
  max-width: 820px;
}

.race-assets__rows > .race-assets__track {
  border-top: 1px solid var(--c-line);
}

.race-assets__track.is-dragged {
  background: var(--c-blue-soft);
}

.race-assets__names {
  margin-bottom: -16px;
  color: var(--c-text-2);
  font-size: 13px;
  font-weight: 550;
}

.race-assets__names > span:nth-child(n + 3) {
  padding-inline: 12px;
}

.race-assets__lap {
  font-variant-numeric: tabular-nums;
  text-align: right;
}

.race-assets__grip {
  display: grid;
  place-items: center;
  width: 24px;
  height: 44px;
  padding: 0;
  border: 0;
  border-radius: var(--r-xs);
  background: transparent;
  color: var(--c-text-3);
  cursor: grab;
  touch-action: none;
}

.race-assets__grip:hover {
  color: var(--c-text);
}

.race-assets__grip:active {
  cursor: grabbing;
}

.race-assets__grip:disabled {
  color: var(--c-line-strong);
  cursor: default;
}

.race-assets__grip:focus-visible,
.race-assets__photo:focus-within {
  outline: 2px solid var(--bm-blue-bright);
  outline-offset: 2px;
}

.race-assets__photo {
  position: relative;
  display: block;
  width: 80px;
  height: 46px;
  overflow: hidden;
  border: 1px solid var(--c-line);
  border-radius: var(--r-xs);
  background: var(--c-sunken);
  cursor: pointer;
}

.race-assets__photo img {
  display: block;
  width: 100%;
  height: 100%;
  object-fit: contain;
}

.race-assets__photo-over {
  position: absolute;
  inset: 0;
  display: grid;
  place-items: center;
  background: rgba(2, 4, 9, 0.6);
  color: #fff;
  opacity: 0;
  transition: opacity var(--dur-1);
}

.race-assets__photo.is-empty .race-assets__photo-over {
  background: transparent;
  color: var(--c-text-3);
}

.race-assets__photo:hover .race-assets__photo-over,
.race-assets__photo:focus-within .race-assets__photo-over,
.race-assets__photo.is-empty .race-assets__photo-over,
.race-assets__photo-over.is-on {
  opacity: 1;
}

.race-assets__photo.is-off {
  border-style: dashed;
  cursor: not-allowed;
}

.race-assets__spin {
  animation: race-assets-spin 900ms linear infinite;
}

@keyframes race-assets-spin {
  to {
    transform: rotate(1turn);
  }
}

/* ---------- Cars and models ---------- */
.race-assets__class {
  display: flex;
  align-items: end;
  justify-content: space-between;
  gap: 12px;
}

.race-assets__class .adm-field {
  flex: 0 1 320px;
}

.race-assets__class .adm-actions {
  flex-wrap: nowrap;
  gap: 0;
}

.race-assets__grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(min(100%, 300px), 1fr));
  gap: 0 28px;
}

.race-assets__grid > li {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 40px;
  align-items: center;
  gap: 4px;
  padding: 3px 0;
  border-bottom: 1px solid var(--c-line);
}

.race-assets__grid--models > li {
  grid-template-columns: 60px minmax(0, 1fr) 40px;
}

/* ---------- Unsaved work keeps its buttons on screen ---------- */
.race-assets--dirty :deep(.adm-block__actions) {
  position: sticky;
  bottom: 12px;
  z-index: 10;
  margin-inline: -12px;
  padding: 10px 12px;
  border: 1px solid var(--c-line-strong);
  border-radius: var(--r-md);
  background: var(--c-surface-solid);
}

@media (max-width: 860px) {
  /* Above the site's tab bar. */
  .race-assets--dirty :deep(.adm-block__actions) {
    bottom: calc(92px + env(safe-area-inset-bottom));
  }
}

@container adm-feed (max-width: 560px) {
  /* The bar itself says so; it stays one line high. */
  .race-assets__unsaved {
    position: absolute;
    width: 1px;
    height: 1px;
    overflow: hidden;
    clip-path: inset(50%);
  }

  .race-assets__views {
    overflow-x: auto;
  }

  .race-assets__views :deep(.segmented__option) {
    padding-inline: 11px;
  }

  .race-assets__names {
    display: none;
  }

  .race-assets__track {
    grid-template-columns: 24px 72px minmax(0, 1fr) 44px;
    gap: 2px 8px;
  }

  .race-assets__grip {
    grid-row: 1 / 3;
  }

  .race-assets__photo {
    grid-row: 1 / 3;
    width: 72px;
    height: 56px;
  }

  .race-assets__track > .adm-cell {
    grid-column: 3;
  }

  .race-assets__track > .race-assets__lap {
    grid-row: 2;
    text-align: left;
  }

  .race-assets__track > .ui-btn {
    grid-row: 1 / 3;
    grid-column: 4;
  }

  .race-assets__search {
    flex: 1 1 100%;
  }
}

@media (pointer: coarse) {
  .race-assets__grid > li {
    grid-template-columns: minmax(0, 1fr) 44px;
  }

  .race-assets__grid--models > li {
    grid-template-columns: 60px minmax(0, 1fr) 44px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .race-assets__spin {
    animation-duration: 3s;
  }
}
</style>
