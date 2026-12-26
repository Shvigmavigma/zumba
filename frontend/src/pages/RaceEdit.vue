<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { api } from '../api'
import { CREW_MAX_PILOTS } from '../crews'
import { gameOptions } from '../i18nLabels'
import ZonedTimeNote from '../ui/ZonedTimeNote.vue'
import { activeTimeZone, dateTimeToIso, timeZoneLabel, toDateTimeInput } from '../timezone'

const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const isEdit = route.params.id && route.path.endsWith('/edit')
const pageTitle = computed(() => t(isEdit ? 'raceEdit.editTitle' : 'raceEdit.createTitle'))
const gameChoices = computed(() => gameOptions(t))
const error = ref('')
const raceAssets = ref({ tracks: [], classes: [], games: {} })
const assetGames = ['ACC', 'AC', 'iRacing', 'LMU']
const defaultWeatherChances = () => ({
  clear: 100,
  partly_cloudy: 0,
  overcast: 0,
  light_rain: 0,
  heavy_rain: 0,
  storm: 0
})
const form = ref({
  name: '',
  description: '',
  server_link: '',
  lmu_results_at: '',
  registration_start: '',
  datetime_start: '',
  datetime_end: '',
  practice_start_time: '',
  practice_end_time: '',
  qualification_start_time: '',
  qualification_end_time: '',
  race_session_start_time: '',
  race_session_end_time: '',
  briefing_start_time: '',
  briefing_end_time: '',
  required_pit_stops: 0,
  max_pilots: 32,
  car_class: '',
  track: '',
  mods_pack: [],
  allowed_cars: [],
  weather_chances: defaultWeatherChances(),
  track_temperature: 25,
  game: 'ACC',
  has_qualification: true,
  is_team_event: false,
  is_crew_event: false,
  crew_max_pilots: null,
  is_official: false
})
// Date inputs are read in the pilot's chosen zone, captured when the page
// opened; untouched dates go back to the API exactly as they came.
const DATE_KEYS = ['registration_start', 'datetime_end', 'datetime_start', 'lmu_results_at']
const inputZone = ref(activeTimeZone())
const dateOriginals = ref({})
const dateChoices = ref({})
const modsText = ref('')
const carsText = ref('')
const isAssetRace = computed(() => assetGames.includes(form.value.game))
const isLmuRace = computed(() => form.value.game === 'LMU')
/** The backend splits only single Assetto Corsa races into classes. */
const takesClasses = computed(() => form.value.game === 'AC' && !form.value.championship_id)
const MAX_CLASSES = 8
// Solo, team or crew race: one choice, stored as the two flags the API keeps.
const raceFormat = computed({
  get: () => (form.value.is_crew_event ? 'crew' : form.value.is_team_event ? 'team' : 'solo'),
  set: (value) => {
    form.value.is_team_event = value === 'team'
    form.value.is_crew_event = value === 'crew'
    if (value === 'crew' && !form.value.crew_max_pilots) form.value.crew_max_pilots = 2
  }
})
const currentRaceAssets = computed(() => {
  if (form.value.game === 'ACC') return raceAssets.value.games?.ACC || raceAssets.value
  return raceAssets.value.games?.[form.value.game] || { tracks: [], classes: [] }
})
const trackChoices = computed(() => withCurrent(currentRaceAssets.value.tracks || [], form.value.track))
// Names of the race's classes: two or more make it multiclass.
const chosenClasses = ref([])
const classChoices = computed(() => {
  const classes = currentRaceAssets.value.classes || []
  // Without a list for the game the classes of the saved race still show.
  if (classes.length) return classes
  return chosenClasses.value.map((name) => form.value.car_classes?.find((item) => item.name === name) || { name, cars: form.value.allowed_cars || [] })
})
const selectedClasses = computed(() => classChoices.value.filter((item) => chosenClasses.value.includes(item.name)))
const selectedClassCars = computed(() => selectedClasses.value.flatMap((item) => item.cars))
/** The other races take one class. */
const singleClass = computed({
  get: () => chosenClasses.value[0] || '',
  set: (name) => { chosenClasses.value = [name] }
})
const weatherConditions = computed(() => [
  { key: 'clear', label: t('weather.clear') },
  { key: 'partly_cloudy', label: t('weather.partlyCloudy') },
  { key: 'overcast', label: t('weather.overcast') },
  { key: 'light_rain', label: t('weather.lightRain') },
  { key: 'heavy_rain', label: t('weather.heavyRain') },
  { key: 'storm', label: t('weather.storm') }
])
const sessionTimeFields = computed(() => [
  { key: 'briefing', label: t('raceEdit.briefing'), start: 'briefing_start_time', end: 'briefing_end_time' },
  { key: 'practice', label: t('raceEdit.practice'), start: 'practice_start_time', end: 'practice_end_time' },
  { key: 'qualification', label: t('raceEdit.qualification'), start: 'qualification_start_time', end: 'qualification_end_time' },
  { key: 'race', label: t('raceEdit.race'), start: 'race_session_start_time', end: 'race_session_end_time' }
])

function withCurrent(items, current) {
  if (!current || items.includes(current)) return items
  return [...items, current]
}

function isKnownTrack(value) {
  return (currentRaceAssets.value.tracks || []).includes(value)
}

function isKnownClass(value) {
  return (currentRaceAssets.value.classes || []).some((item) => item.name === value)
}

function toIso(key, wall = form.value[key]) {
  return dateTimeToIso(wall, inputZone.value, { original: dateOriginals.value[key] || undefined, choice: dateChoices.value[key] })
}

function timeField(value) {
  return value ? String(value).slice(0, 5) : ''
}

function applyAssetDefaults({ forceCars = false } = {}) {
  if (!isAssetRace.value) return
  if ((!form.value.track || !isKnownTrack(form.value.track)) && currentRaceAssets.value.tracks.length) {
    form.value.track = currentRaceAssets.value.tracks[0]
  }
  if (currentRaceAssets.value.classes.length) {
    chosenClasses.value = chosenClasses.value.filter(isKnownClass)
    if (!chosenClasses.value.length) chosenClasses.value = [currentRaceAssets.value.classes[0].name]
  }
  if (forceCars || !form.value.allowed_cars.length) {
    form.value.allowed_cars = [...selectedClassCars.value]
  } else {
    form.value.allowed_cars = form.value.allowed_cars.filter((car) => selectedClassCars.value.includes(car))
  }
  if (!form.value.allowed_cars.length && selectedClassCars.value.length) {
    form.value.allowed_cars = [...selectedClassCars.value]
  }
}

function handleGameChange() {
  form.value.track = ''
  chosenClasses.value = []
  form.value.allowed_cars = []
  if (isLmuRace.value && !form.value.lmu_results_at) {
    form.value.lmu_results_at = form.value.datetime_start
  }
  if (!isLmuRace.value) form.value.lmu_results_at = ''
  applyAssetDefaults({ forceCars: true })
}

function handleClassChange() {
  applyAssetDefaults({ forceCars: true })
}

/** A class comes with all its cars and leaves with them; the ticks of the others stay. */
function toggleClass(item) {
  const chosen = chosenClasses.value.includes(item.name)
  chosenClasses.value = chosen ? chosenClasses.value.filter((name) => name !== item.name) : [...chosenClasses.value, item.name]
  setClassCars(item, !chosen)
}

function pickedCars(item) {
  return item.cars.filter((car) => form.value.allowed_cars.includes(car))
}

function setClassCars(item, picked) {
  const others = form.value.allowed_cars.filter((car) => !item.cars.includes(car))
  form.value.allowed_cars = picked ? [...others, ...item.cars] : others
}

async function submit() {
  error.value = ''
  try {
    const allowedCars = isLmuRace.value
      ? []
      : isAssetRace.value
      ? form.value.allowed_cars.filter(Boolean)
      : carsText.value.split('\n').map((item) => item.trim()).filter(Boolean)
    if (!isLmuRace.value && isAssetRace.value && (!allowedCars.length || selectedClasses.value.some((item) => !pickedCars(item).length))) throw new Error(t('raceAssets.chooseCars'))
    const body = {
      ...form.value,
      // Not edited here, and the copy the browser gets has no Steam IDs: sent back, it would replace the stored results.
      results: undefined,
      description: isLmuRace.value ? (form.value.description || '') : form.value.description,
      registration_start: toIso('registration_start'),
      datetime_start: toIso('datetime_start'),
      datetime_end: toIso('datetime_end'),
      practice_start_time: form.value.practice_start_time || null,
      practice_end_time: form.value.practice_end_time || null,
      qualification_start_time: form.value.qualification_start_time || null,
      qualification_end_time: form.value.qualification_end_time || null,
      race_session_start_time: form.value.race_session_start_time || null,
      race_session_end_time: form.value.race_session_end_time || null,
      briefing_start_time: form.value.briefing_start_time || null,
      briefing_end_time: form.value.briefing_end_time || null,
      lmu_results_at: isLmuRace.value
        ? (form.value.lmu_results_at ? toIso('lmu_results_at') : toIso('datetime_start'))
        : null,
      max_pilots: isLmuRace.value ? 1 : form.value.max_pilots,
      track: form.value.track,
      car_class: isAssetRace.value ? selectedClasses.value[0]?.name : form.value.car_class,
      car_classes: takesClasses.value && selectedClasses.value.length > 1 ? selectedClasses.value.map((item) => ({ name: item.name, cars: pickedCars(item) })) : [],
      mods_pack: isLmuRace.value ? [] : modsText.value.split('\n').map((item) => item.trim()).filter(Boolean),
      allowed_cars: allowedCars,
      has_qualification: isLmuRace.value ? false : form.value.has_qualification,
      is_team_event: !isLmuRace.value && form.value.is_team_event,
      is_crew_event: !isLmuRace.value && form.value.is_crew_event,
      crew_max_pilots: !isLmuRace.value && form.value.is_crew_event ? Number(form.value.crew_max_pilots) : null
    }
    const race = isEdit
      ? await api(`/races/${route.params.id}`, { method: 'PATCH', body })
      : await api('/races', { method: 'POST', body })
    router.push(`/races/${race.id}`)
  } catch (err) {
    const message = String(err?.message || '')
    error.value = message.startsWith('formTime.') ? t(message) : message
  }
}

onMounted(async () => {
  raceAssets.value = await api('/race-assets')
  if (!isEdit) {
    applyAssetDefaults()
    return
  }
  const race = await api(`/races/${route.params.id}`)
  form.value = {
    ...race,
    weather_chances: { ...defaultWeatherChances(), ...(race.weather_chances || {}) },
    track_temperature: race.track_temperature ?? 25,
    registration_start: toDateTimeInput(race.registration_start, inputZone.value),
    datetime_start: toDateTimeInput(race.datetime_start, inputZone.value),
    datetime_end: toDateTimeInput(race.datetime_end, inputZone.value),
    practice_start_time: timeField(race.practice_start_time),
    practice_end_time: timeField(race.practice_end_time),
    qualification_start_time: timeField(race.qualification_start_time),
    qualification_end_time: timeField(race.qualification_end_time),
    race_session_start_time: timeField(race.race_session_start_time),
    race_session_end_time: timeField(race.race_session_end_time),
    briefing_start_time: timeField(race.briefing_start_time),
    briefing_end_time: timeField(race.briefing_end_time),
    required_pit_stops: race.required_pit_stops ?? 0,
    lmu_results_at: race.lmu_results_at ? toDateTimeInput(race.lmu_results_at, inputZone.value) : ''
  }
  dateOriginals.value = Object.fromEntries(DATE_KEYS.map((key) => [key, race[key] || null]))
  modsText.value = race.mods_pack?.join('\n') || ''
  carsText.value = race.allowed_cars?.join('\n') || ''
  chosenClasses.value = race.car_classes?.length ? race.car_classes.map((item) => item.name) : [race.car_class]
  applyAssetDefaults()
})
</script>

<template>
  <section class="section card">
    <h1>{{ pageTitle }}</h1>
    <form v-flow class="form" @submit.prevent="submit">
      <div class="form-row">
        <label class="field"><span>{{ t('fields.name') }}</span><input v-model="form.name" required /></label>
        <label class="field">
          <span>{{ t('fields.track') }}</span>
          <select v-if="isAssetRace" v-model="form.track" required>
            <option v-for="track in trackChoices" :key="track" :value="track">{{ track }}</option>
          </select>
          <input v-else v-model="form.track" required />
        </label>
      </div>
      <label v-if="!isLmuRace" class="field"><span>{{ t('fields.description') }}</span><textarea v-model="form.description" required /></label>
      <div v-flow :class="{ 'form-row': !takesClasses }">
        <label class="field"><span>{{ isLmuRace ? t('fields.linkUrl') : t('fields.serverLink') }}</span><input v-model="form.server_link" required /></label>
        <label v-if="!takesClasses" class="field">
          <span>{{ t('fields.class') }}</span>
          <select v-if="isAssetRace" v-model="singleClass" required @change="handleClassChange">
            <option v-for="item in classChoices" :key="item.name" :value="item.name">{{ item.name }}</option>
          </select>
          <input v-else v-model="form.car_class" required />
        </label>
      </div>
      <section class="race-registration-window-editor">
        <div class="section-header compact">
          <div><h3>{{ t('raceEdit.registrationWindow') }}</h3><p class="muted">{{ t('formTime.zone', { zone: timeZoneLabel(inputZone) }) }}</p></div>
        </div>
        <div class="race-registration-window-fields">
          <label class="field"><span>{{ t('fields.registrationStart') }}</span><input v-model="form.registration_start" type="datetime-local" required /><ZonedTimeNote :wall="form.registration_start" :zone="inputZone" :original="dateOriginals.registration_start || ''" :choice="dateChoices.registration_start || null" @update:choice="dateChoices.registration_start = $event" /></label>
          <label class="field"><span>{{ t('fields.registrationEnd') }}</span><input v-model="form.datetime_end" type="datetime-local" required /><ZonedTimeNote :wall="form.datetime_end" :zone="inputZone" :original="dateOriginals.datetime_end || ''" :choice="dateChoices.datetime_end || null" @update:choice="dateChoices.datetime_end = $event" /></label>
        </div>
      </section>
      <label class="field"><span>{{ t('fields.raceTime') }}</span><input v-model="form.datetime_start" type="datetime-local" required /><ZonedTimeNote :wall="form.datetime_start" :zone="inputZone" :original="dateOriginals.datetime_start || ''" :choice="dateChoices.datetime_start || null" @update:choice="dateChoices.datetime_start = $event" /></label>
      <section class="race-session-times-editor">
        <div class="section-header compact">
          <div><h3>{{ t('raceEdit.sessionTimes') }}</h3><p class="muted">{{ t('raceEdit.sessionTimesZone') }}</p></div>
        </div>
        <div class="race-session-time-grid">
          <div v-for="session in sessionTimeFields" :key="session.key" class="race-session-time-row">
            <strong>{{ session.label }}</strong>
            <label class="field">
              <span>{{ t('raceEdit.sessionStart') }}</span>
              <input v-model="form[session.start]" type="time" />
            </label>
            <label class="field">
              <span>{{ t('raceEdit.sessionEnd') }}</span>
              <input v-model="form[session.end]" type="time" />
            </label>
          </div>
        </div>
      </section>
      <section class="race-weather-editor">
        <div class="section-header compact">
          <div>
            <h3>{{ t('weather.title') }}</h3>
            <p class="muted">{{ t('weather.hint') }}</p>
          </div>
        </div>
        <div class="race-weather-grid">
          <label v-for="condition in weatherConditions" :key="condition.key" class="field">
            <span>{{ condition.label }}</span>
            <input v-model.number="form.weather_chances[condition.key]" type="number" min="0" max="100" step="1" />
          </label>
          <label class="field">
            <span>{{ t('weather.trackTemperature') }}</span>
            <input v-model.number="form.track_temperature" type="number" min="-50" max="80" step="0.1" />
          </label>
        </div>
      </section>
      <label v-if="isLmuRace" class="field">
        <span>{{ t('fields.lmuResultsAt') }}</span>
        <input v-model="form.lmu_results_at" type="datetime-local" required /><ZonedTimeNote :wall="form.lmu_results_at" :zone="inputZone" :original="dateOriginals.lmu_results_at || ''" :choice="dateChoices.lmu_results_at || null" @update:choice="dateChoices.lmu_results_at = $event" />
      </label>
      <div v-flow class="form-row race-edit-main-settings">
        <label v-if="!isLmuRace" class="field"><span>{{ t('fields.maxPilots') }}</span><input v-model.number="form.max_pilots" type="number" min="1" required /></label>
        <label class="field"><span>{{ t('raceDetails.mandatoryPitStops') }}</span><input v-model.number="form.required_pit_stops" type="number" min="0" max="20" step="1" required /></label>
        <label class="field">
          <span>{{ t('fields.game') }}</span>
          <select v-model="form.game" @change="handleGameChange">
            <option v-for="option in gameChoices" :key="option.value" :value="option.value">{{ option.label }}</option>
          </select>
        </label>
      </div>
      <div v-if="!isLmuRace" v-flow class="form-row">
        <label class="field"><span>{{ t('fields.modsUrls') }}</span><textarea v-model="modsText" /></label>
        <label v-if="!isAssetRace" class="field"><span>{{ t('fields.allowedCars') }}</span><textarea v-model="carsText" /></label>
      </div>
      <template v-if="isAssetRace && !isLmuRace">
        <section v-if="takesClasses" v-flow class="race-classes-editor">
          <div class="section-header compact">
            <div><h3 id="race-classes-title">{{ t('carField.editorClasses') }}</h3><p class="muted">{{ t('carField.editorClassesHint') }}</p></div>
          </div>
          <p v-if="form.results" class="error">{{ t('carField.staleResults') }}</p>
          <div v-flow class="race-class-options" role="group" aria-labelledby="race-classes-title">
            <label v-for="item in classChoices" :key="item.name" class="race-car-option">
              <input type="checkbox" :checked="chosenClasses.includes(item.name)" :disabled="chosenClasses.includes(item.name) ? chosenClasses.length === 1 : chosenClasses.length >= MAX_CLASSES" @change="toggleClass(item)" />
              <span>{{ item.name }}</span>
            </label>
          </div>
          <div v-for="item in selectedClasses" :key="item.name" class="race-class-cars" role="group" :aria-label="`${t('fields.allowedCars')}: ${item.name}`">
            <div class="race-car-picker-head">
              <strong>{{ item.name }}</strong>
              <span class="pill">{{ t('raceAssets.selectedCars', { count: pickedCars(item).length, total: item.cars.length }) }}</span>
              <button class="button small" type="button" :disabled="!item.cars.length" @click="setClassCars(item, pickedCars(item).length < item.cars.length)">
                {{ pickedCars(item).length === item.cars.length ? t('common.clear') : t('raceAssets.selectAll') }}
              </button>
            </div>
            <div v-flow class="race-class-options">
              <label v-for="car in item.cars" :key="car" class="race-car-option">
                <input v-model="form.allowed_cars" type="checkbox" :value="car" />
                <span>{{ car }}</span>
              </label>
            </div>
          </div>
        </section>
        <div v-for="item in takesClasses ? [] : selectedClasses" :key="item.name" class="field race-car-picker is-required">
          <span>{{ t('fields.allowedCars') }}: {{ item.name }}</span>
          <div class="race-car-picker-head">
            <button class="button small" type="button" :disabled="!item.cars.length" @click="setClassCars(item, pickedCars(item).length < item.cars.length)">
              {{ pickedCars(item).length === item.cars.length ? t('common.clear') : t('raceAssets.selectAll') }}
            </button>
            <span class="pill">{{ t('raceAssets.selectedCars', { count: pickedCars(item).length, total: item.cars.length }) }}</span>
          </div>
          <div v-flow class="race-car-grid">
            <label v-for="car in item.cars" :key="car" class="race-car-option">
              <input v-model="form.allowed_cars" type="checkbox" :value="car" />
              <span>{{ car }}</span>
            </label>
          </div>
        </div>
      </template>
      <label v-if="!isLmuRace"><input v-model="form.has_qualification" type="checkbox" /> {{ t('fields.qualification') }}</label>
      <div v-if="!isLmuRace" v-flow class="form-row">
        <label class="field">
          <span>{{ t('crews.format.label') }}</span>
          <select v-model="raceFormat">
            <option value="solo">{{ t('crews.format.solo') }}</option>
            <option value="team">{{ t('crews.format.team') }}</option>
            <option value="crew">{{ t('crews.format.crew') }}</option>
          </select>
        </label>
        <label v-if="raceFormat === 'crew'" class="field">
          <span>{{ t('crews.format.maxPilots') }}</span>
          <input v-model.number="form.crew_max_pilots" type="number" min="1" :max="CREW_MAX_PILOTS" step="1" required />
        </label>
      </div>
      <p v-if="raceFormat === 'crew'" class="muted">{{ t('crews.format.crewHint') }}</p>
      <label v-if="!isLmuRace"><input v-model="form.is_official" type="checkbox" /> {{ t('fields.officialRace') }}</label>
      <p v-if="error" class="error">{{ error }}</p>
      <button class="button primary" type="submit">{{ t('common.save') }}</button>
    </form>
  </section>
</template>
