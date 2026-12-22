<script setup>
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { Plus, Trash2 } from 'lucide-vue-next'
import { api } from '../api'
import { updateRaceAssetsCache } from '../raceDisplay'
import SegmentedControl from '../ui/SegmentedControl.vue'
import AdminBlock from './admin/AdminBlock.vue'
import SaveActions from './admin/SaveActions.vue'

const { t } = useI18n()
const emit = defineEmits(['error'])

const raceAssetGames = ['ACC', 'AC', 'iRacing', 'LMU']
const raceAssetGameOptions = raceAssetGames.map((game) => ({ value: game, label: game }))
const raceAssetGame = ref('ACC')
const raceAssetsByGame = ref(defaultRaceAssetsByGame())
const raceAssetsSaving = ref(false)
const raceAssetsSaved = ref(false)
const isCollapsed = ref(false)
const accCarModelMappings = ref([])
const activeRaceAssetsDraft = computed(() => raceAssetsByGame.value[raceAssetGame.value])

function emptyRaceAssetDraft() {
  return { tracksText: '', classes: [], trackImages: {}, trackExpectedLaps: {} }
}

function defaultRaceAssetsByGame() {
  return Object.fromEntries(raceAssetGames.map((game) => [game, emptyRaceAssetDraft()]))
}

function draftFromConfig(config = {}) {
  return {
    tracksText: (config.tracks || []).join('\n'),
    trackImages: { ...(config.track_images || {}) },
    trackExpectedLaps: Object.fromEntries(
      Object.entries(config.expected_average_lap_ms || {}).map(([track, lapMs]) => [track, formatLapDuration(lapMs)])
    ),
    classes: (config.classes || []).map((item) => ({
      name: item.name,
      carsText: (item.cars || []).join('\n')
    }))
  }
}

function normalizeRaceAssetsDraft(config = {}) {
  const games = config.games || {}
  return {
    ACC: draftFromConfig(games.ACC || config),
    AC: draftFromConfig(games.AC),
    iRacing: draftFromConfig(games.iRacing),
    LMU: draftFromConfig(games.LMU)
  }
}

function trackNames(draft = emptyRaceAssetDraft()) {
  return draft.tracksText.split('\n').map((item) => item.trim()).filter(Boolean)
}

const activeTrackNames = computed(() => trackNames(activeRaceAssetsDraft.value))

function formatLapDuration(value) {
  if (!Number.isFinite(Number(value))) return ''
  const totalMs = Math.max(0, Math.round(Number(value)))
  const minutes = Math.floor(totalMs / 60000)
  const seconds = Math.floor((totalMs % 60000) / 1000)
  const millis = totalMs % 1000
  return `${minutes}:${String(seconds).padStart(2, '0')}.${String(millis).padStart(3, '0')}`
}

function parseLapDuration(value) {
  const raw = String(value || '').trim()
  if (!raw) return null
  const parts = raw.split(':').map((part) => Number(part.replace(',', '.')))
  if (parts.length > 3 || parts.some((part) => !Number.isFinite(part))) throw new Error(t('adminUsers.raceAssetsInvalidLap'))
  const seconds = parts.length === 1
    ? parts[0]
    : parts.length === 2
      ? parts[0] * 60 + parts[1]
      : parts[0] * 3600 + parts[1] * 60 + parts[2]
  if (seconds <= 0) throw new Error(t('adminUsers.raceAssetsInvalidLap'))
  return Math.round(seconds * 1000)
}

function carModelMappingsFromConfig(config = {}) {
  return Object.entries(config.car_model_ids || {}).map(([name, id]) => ({
    name,
    id: Number(id)
  }))
}

function configFromDraft(draft = emptyRaceAssetDraft()) {
  const tracks = trackNames(draft)
  const knownTracks = new Set(tracks)
  const expected_average_lap_ms = Object.fromEntries(
    tracks
      .map((track) => [track, parseLapDuration(draft.trackExpectedLaps?.[track])])
      .filter(([, lapMs]) => lapMs !== null)
  )
  return {
    tracks,
    track_images: Object.fromEntries(Object.entries(draft.trackImages || {}).filter(([track, url]) => knownTracks.has(track) && url)),
    expected_average_lap_ms,
    classes: draft.classes
      .map((item) => ({
        name: item.name.trim(),
        cars: item.carsText.split('\n').map((car) => car.trim()).filter(Boolean)
      }))
      .filter((item) => item.name)
  }
}

function setError(err) {
  emit('error', err?.message || String(err || ''))
}

async function loadRaceAssets() {
  try {
    emit('error', '')
    const config = await api('/race-assets')
    raceAssetsByGame.value = normalizeRaceAssetsDraft(config)
    accCarModelMappings.value = carModelMappingsFromConfig(config)
  } catch (err) {
    setError(err)
  }
}

function addCarModelMapping() {
  accCarModelMappings.value = [...accCarModelMappings.value, { id: 0, name: '' }]
}

function removeCarModelMapping(index) {
  accCarModelMappings.value = accCarModelMappings.value.filter((_, itemIndex) => itemIndex !== index)
}

function addRaceAssetClass() {
  activeRaceAssetsDraft.value.classes = [...activeRaceAssetsDraft.value.classes, { name: '', carsText: '' }]
}

function removeRaceAssetClass(index) {
  activeRaceAssetsDraft.value.classes = activeRaceAssetsDraft.value.classes.filter((_, itemIndex) => itemIndex !== index)
}

async function saveRaceAssets() {
  raceAssetsSaving.value = true
  raceAssetsSaved.value = false
  emit('error', '')
  try {
    const games = Object.fromEntries(raceAssetGames.map((game) => [game, configFromDraft(raceAssetsByGame.value[game])]))
    const config = await api('/race-assets', {
      method: 'PATCH',
      body: {
        ...games.ACC,
        games,
        car_model_ids: Object.fromEntries(
          accCarModelMappings.value
            .map((item) => [String(item.name || '').trim(), Number(item.id)])
            .filter(([name, id]) => name && Number.isInteger(id) && id >= 0 && id <= 100)
        )
      }
    })
    raceAssetsByGame.value = normalizeRaceAssetsDraft(config)
    accCarModelMappings.value = carModelMappingsFromConfig(config)
    updateRaceAssetsCache(config)
    raceAssetsSaved.value = true
  } catch (err) {
    setError(err)
  } finally {
    raceAssetsSaving.value = false
  }
}

onMounted(loadRaceAssets)
</script>

<template>
  <AdminBlock tag="form" :title="t('adminUsers.raceAssetsTitle')" :hint="t('adminUsers.raceAssetsHint')" :collapsed="isCollapsed" @toggle="isCollapsed = !isCollapsed" @submit="saveRaceAssets">
    <div><SegmentedControl v-model="raceAssetGame" :options="raceAssetGameOptions" size="sm" :aria-label="t('fields.game')" /></div>

    <div class="race-assets__tracks">
      <label class="adm-field">
        <span>{{ t('adminUsers.raceAssetsTracks') }}</span>
        <textarea v-model="activeRaceAssetsDraft.tracksText" class="ui-textarea" rows="10" required></textarea>
      </label>
      <section class="adm-part" aria-labelledby="expected-average-lap-title">
        <h3 id="expected-average-lap-title">{{ t('adminUsers.expectedAverageLap') }}</h3>
        <div v-if="activeTrackNames.length" class="race-assets__laps">
          <label v-for="track in activeTrackNames" :key="track" class="adm-setting">
            <span>{{ track }}</span>
            <input v-model="activeRaceAssetsDraft.trackExpectedLaps[track]" class="ui-input" type="text" inputmode="decimal" placeholder="1:48.500" :aria-label="`${t('adminUsers.expectedAverageLap')}: ${track}`" />
          </label>
        </div>
        <p v-else class="adm-note">{{ t('adminUsers.expectedAverageLapEmpty') }}</p>
        <p class="adm-note">{{ t('adminUsers.expectedAverageLapHint') }}</p>
      </section>
    </div>

    <section class="adm-part">
      <div class="adm-part__head">
        <h3>{{ t('adminUsers.raceAssetsClasses') }}</h3>
        <button class="ui-btn ui-btn--sm" type="button" @click="addRaceAssetClass"><Plus :size="15" />{{ t('adminUsers.addRaceClass') }}</button>
      </div>
      <div v-if="activeRaceAssetsDraft.classes.length" class="adm-list">
        <div v-for="(item, index) in activeRaceAssetsDraft.classes" :key="index" class="race-assets__class">
          <label class="adm-field"><span>{{ t('fields.class') }}</span><input v-model="item.name" class="ui-input" required /></label>
          <label class="adm-field"><span>{{ t('fields.allowedCars') }}</span><textarea v-model="item.carsText" class="ui-textarea" rows="4" required></textarea></label>
          <button class="ui-btn ui-btn--ghost ui-btn--icon" type="button" :title="t('common.delete')" :aria-label="`${t('common.delete')}: ${item.name || index + 1}`" @click="removeRaceAssetClass(index)"><Trash2 :size="16" /></button>
        </div>
      </div>
    </section>

    <section v-if="raceAssetGame === 'ACC'" class="adm-part">
      <div class="adm-part__head">
        <h3>{{ t('adminUsers.raceAssetsCarModelMap') }}</h3>
        <button class="ui-btn ui-btn--sm" type="button" @click="addCarModelMapping"><Plus :size="15" />{{ t('adminUsers.addCarModel') }}</button>
      </div>
      <p class="adm-note">{{ t('adminUsers.raceAssetsCarModelMapHint') }}</p>
      <div v-if="accCarModelMappings.length" class="race-assets__models">
        <div v-for="(item, index) in accCarModelMappings" :key="index" class="race-assets__model">
          <input v-model.number="item.id" class="ui-input ui-mono" type="number" min="0" max="100" required :aria-label="`${t('adminUsers.carModelId')}: ${item.name || index + 1}`" :title="t('adminUsers.carModelId')" />
          <input v-model="item.name" class="ui-input" required :aria-label="t('adminUsers.carModelName')" :placeholder="t('adminUsers.carModelName')" />
          <button class="ui-btn ui-btn--ghost ui-btn--icon" type="button" :title="t('common.delete')" :aria-label="`${t('common.delete')}: ${item.name || item.id}`" @click="removeCarModelMapping(index)"><Trash2 :size="16" /></button>
        </div>
      </div>
    </section>
    <template #actions><SaveActions :saving="raceAssetsSaving" :saved="raceAssetsSaved" /></template>
  </AdminBlock>
</template>

<style scoped>
.race-assets__tracks {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 20px 32px;
}

.race-assets__tracks .ui-textarea {
  height: 100%;
  min-height: 280px;
}

.race-assets__tracks > .adm-field {
  align-content: stretch;
  grid-template-rows: auto 1fr;
}

.race-assets__laps {
  max-height: 340px;
  padding-right: 12px;
  overflow: auto;
  scrollbar-width: thin;
}

.race-assets__laps .adm-setting {
  padding: 4px 2px;
}

.race-assets__class {
  display: grid;
  grid-template-columns: minmax(0, 200px) minmax(0, 1fr) auto;
  gap: 12px;
  padding: 14px 0;
}

.race-assets__class > .ui-btn {
  align-self: start;
  margin-top: 24px;
}

.race-assets__class:first-child {
  padding-top: 0;
}

.race-assets__models {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(min(100%, 300px), 1fr));
  gap: 8px 24px;
}

.race-assets__model {
  display: grid;
  grid-template-columns: 72px minmax(0, 1fr) auto;
  align-items: center;
  gap: 8px;
}

@container adm-feed (max-width: 700px) {
  .race-assets__tracks {
    grid-template-columns: minmax(0, 1fr);
  }

  .race-assets__class {
    grid-template-columns: minmax(0, 1fr) auto;
  }

  .race-assets__class > :nth-child(2) {
    grid-row: 2;
    grid-column: 1 / -1;
  }
}
</style>
