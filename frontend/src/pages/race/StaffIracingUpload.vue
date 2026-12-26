<script setup>
// Staff: results of an iRacing race from the JSON file of the session. The
// file is previewed first; drivers and cars the site does not know are settled
// by hand, and only then the results are stored.
import { computed, onBeforeUnmount, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { AlertTriangle, Check, FileJson, LoaderCircle, Save } from 'lucide-vue-next'
import { api } from '../../api'
import { lapsText } from '../../iracing'
import { state } from '../../store'
import SegmentedControl from '../../ui/SegmentedControl.vue'
import { formatDuration, longTimeLabel, personName, timeLabel } from './raceFormat'
import { LEAVE_OUT, crewQuestions, linksPayload, otherIracingId, previewGap, refusedDriver, unknownDrivers } from './iracingUpload'

const props = defineProps({
  race: { type: Object, required: true },
  pending: { type: Boolean, default: false }
})
const emit = defineEmits(['updated'])
const { t, te } = useI18n()

const PHONE_ROWS = 8
/** The backend takes 20 previews a minute: answers given faster than this share one. */
const PREVIEW_EVERY_MS = 3500

const file = ref(null)
const preview = ref(null)
/** The drivers and pilots of the first preview: an answer takes neither off the list. */
const drivers = ref([])
const candidates = ref([])
const pilotAnswers = ref({})
const crewAnswers = ref({})
/** cust_id: the error the backend refused the pilot chosen for this driver with. */
const refused = ref({})
const reading = ref(false)
const saving = ref(false)
const saved = ref(false)
const error = ref('')
const classFilter = ref('all')
const search = ref('')
const onlyUnknown = ref(false)
const showAll = ref(false)
let requestId = 0
let lastPreviewAt = 0
let previewTimer = 0

const hasResults = computed(() => {
  const stored = props.race.results
  return Boolean((Array.isArray(stored) ? stored : stored?.rows)?.length)
})
const rows = computed(() => preview.value?.rows || [])
const driverCount = computed(() => rows.value.reduce((count, row) => count + row.drivers.length, 0))
const crewRows = computed(() => crewQuestions(preview.value, crewAnswers.value))
const openDrivers = computed(() => drivers.value.filter((driver) => driverState(driver) === 'open').length)
const openCount = computed(() => drivers.value.filter((driver) => driverState(driver) !== 'done').length + crewRows.value.filter((item) => !item.answered).length)
const crewNames = computed(() => new Map((preview.value?.crew_candidates || []).map((crew) => [crew.crew_id, crew.name])))
const eventLine = computed(() => [preview.value?.track, preview.value?.track_config].filter(Boolean).join(', '))
const classOptions = computed(() => [
  { value: 'all', label: t('iracing.upload.allClasses'), count: rows.value.length },
  ...(preview.value?.classes || []).map((item) => ({ value: item.class_id, label: item.class_name, count: item.cars }))
])
const shownRows = computed(() => {
  const text = search.value.trim().toLowerCase()
  return rows.value.filter((row) => (classFilter.value === 'all' || row.class_id === classFilter.value)
    && (!onlyUnknown.value || row.drivers.some((driver) => !driver.user))
    && (!text || [row.name, row.car_model, row.crew?.name, ...row.drivers.flatMap((driver) => [driver.name, siteName(driver)])].join(' ').toLowerCase().includes(text)))
})
const warnings = computed(() => {
  if (!preview.value) return []
  const list = preview.value.warnings || []
  // One line for all of them: a big grid would bury the other warnings.
  const strangers = list.filter((item) => item.code === 'driver_not_registered').map((item) => driverName(item.params.cust_id))
  const missing = (preview.value.missing || []).map((item) => item.name)
  return [
    ...list.filter((item) => !['driver_not_linked', 'driver_not_registered'].includes(item.code)).map(warningText),
    ...(strangers.length ? [t('iracing.warnings.driver_not_registered', { names: strangers.join(', ') })] : []),
    ...(missing.length ? [t('iracing.warnings.missing', { names: missing.join(', ') })] : [])
  ]
})

function siteName(driver) {
  return driver.user ? personName(driver.user, driver.name) : ''
}

function driverName(custId) {
  return rows.value.flatMap((row) => row.drivers).find((driver) => driver.cust_id === custId)?.name || `ID ${custId}`
}

function rowName(rowId) {
  return rows.value.find((row) => row.row_id === rowId)?.name || String(rowId)
}

function crewName(crewId) {
  return crewNames.value.get(crewId) || `#${crewId}`
}

function warningText({ code, params = {} }) {
  const key = `iracing.warnings.${code}`
  if (!te(key)) return code
  return t(key, {
    ...params,
    car: rowName(params.row_id),
    crews: (params.crew_ids || []).map(crewName).join(', '),
    crew: crewName(params.crew_id),
    cars: (params.row_ids || []).map(rowName).join(', ')
  })
}

function driverState(driver) {
  if (refused.value[driver.custId]) return 'refused'
  return pilotAnswers.value[driver.custId] ? 'done' : 'open'
}

function pilotTaken(userId, custId) {
  return Object.entries(pilotAnswers.value).some(([other, answer]) => Number(answer) === userId && Number(other) !== custId)
}

function crewTaken(crewId, rowId) {
  return rows.value.some((row) => row.row_id !== rowId && row.crew?.id === crewId)
}

function candidateLabel(pilot, otherId) {
  const name = pilot.crew_id ? `${pilot.name} (${crewName(pilot.crew_id)})` : pilot.name
  return otherId ? `${name}, ID ${otherId}` : name
}

/** The pilots to choose from: first those the driver's ID can be saved for, then those with another ID. */
function candidateGroups(driver) {
  const pilots = candidates.value.map((pilot) => ({ ...pilot, otherId: otherIracingId(pilot, driver.custId) }))
  return [
    { label: t('iracing.upload.candidates'), pilots: pilots.filter((pilot) => !pilot.otherId) },
    { label: t('iracing.upload.raceOnlyCandidates'), pilots: pilots.filter((pilot) => pilot.otherId) }
  ].filter((group) => group.pilots.length)
}

function answerNote(driver) {
  const answer = pilotAnswers.value[driver.custId]
  if (answer === LEAVE_OUT) return t('iracing.upload.noProfileNote')
  const otherId = otherIracingId(candidates.value.find((pilot) => pilot.user_id === Number(answer)), driver.custId)
  return otherId ? t('iracing.upload.raceOnlyNote') : t('iracing.upload.linkNote', { id: driver.custId })
}

function gapLabel(row) {
  const gap = previewGap(row, rows.value)
  if (gap.kind === 'dq') return 'DQ'
  if (gap.kind === 'noLaps') return t('iracing.results.noLaps')
  if (gap.kind === 'laps') return `+${lapsText(t, state.locale, gap.laps)}`
  return gap.kind === 'time' ? longTimeLabel(gap.ms) : `+${formatDuration(gap.ms)}`
}

function requestBody() {
  const body = new FormData()
  body.append('file', file.value)
  body.append('links', JSON.stringify(linksPayload(pilotAnswers.value, crewAnswers.value, refused.value, candidates.value)))
  return body
}

function reset() {
  requestId += 1
  window.clearTimeout(previewTimer)
  preview.value = null
  drivers.value = []
  candidates.value = []
  pilotAnswers.value = {}
  crewAnswers.value = {}
  refused.value = {}
  classFilter.value = 'all'
  search.value = ''
  onlyUnknown.value = false
  showAll.value = false
  reading.value = false
  error.value = ''
}

function pickFile(event) {
  reset()
  saved.value = false
  file.value = event.target.files?.[0] || null
  if (file.value) loadPreview()
}

function dropFile() {
  reset()
  file.value = null
}

/** Marks the driver a refused link is about; false when the error is about something else. */
function markRefused(err) {
  const custId = refusedDriver(err, pilotAnswers.value)
  if (custId === null || !pilotAnswers.value[custId] || refused.value[custId]) return false
  refused.value = { ...refused.value, [custId]: err }
  // The pilot got another ID after the file was read: from now on only a link for this race can be offered.
  if (err.code === 'iracing_link_conflict') {
    candidates.value = candidates.value.map((pilot) => (pilot.user_id === err.params.user_id ? { ...pilot, iracing_id: err.params.iracing_id } : pilot))
  }
  return true
}

/** Previews the answers so far, soon but not more often than allowed. */
function refreshPreview() {
  requestId += 1
  reading.value = true
  window.clearTimeout(previewTimer)
  previewTimer = window.setTimeout(loadPreview, Math.max(400, lastPreviewAt + PREVIEW_EVERY_MS - Date.now()))
}

async function loadPreview() {
  const current = ++requestId
  lastPreviewAt = Date.now()
  reading.value = true
  error.value = ''
  try {
    const result = await api(`/races/${props.race.id}/results/iracing/preview`, { method: 'POST', body: requestBody() })
    if (current !== requestId) return
    if (!preview.value) {
      drivers.value = unknownDrivers(result)
      candidates.value = result.pilot_candidates || []
    }
    preview.value = result
  } catch (err) {
    if (current !== requestId) return
    // The other answers are still good: they are previewed without the refused one.
    if (markRefused(err)) return refreshPreview()
    error.value = err.message
  } finally {
    if (current === requestId) reading.value = false
  }
}

function answerPilot(driver, answer) {
  const { [driver.custId]: _, ...others } = refused.value
  refused.value = others
  pilotAnswers.value = { ...pilotAnswers.value, [driver.custId]: answer }
  refreshPreview()
}

/** Everyone still unanswered is a guest: open races can have dozens of them. */
function leaveOutRest() {
  const rest = drivers.value.filter((driver) => driverState(driver) === 'open').map((driver) => [driver.custId, LEAVE_OUT])
  pilotAnswers.value = { ...pilotAnswers.value, ...Object.fromEntries(rest) }
}

function answerCrew(row, answer) {
  crewAnswers.value = { ...crewAnswers.value, [row.row_id]: answer }
  refreshPreview()
}

async function save() {
  if (openCount.value || !file.value) return
  saving.value = true
  error.value = ''
  try {
    const race = await api(`/races/${props.race.id}/results/iracing`, { method: 'POST', body: requestBody() })
    dropFile()
    saved.value = true
    emit('updated', race)
  } catch (err) {
    if (!markRefused(err)) error.value = err.message
  } finally {
    saving.value = false
  }
}

onBeforeUnmount(() => window.clearTimeout(previewTimer))
</script>

<template>
  <section v-flow class="staff-block" aria-labelledby="iracing-upload-title">
    <div class="staff-block__head">
      <strong id="iracing-upload-title"><FileJson :size="15" /> {{ t('iracing.upload.title') }}</strong>
      <span>{{ t('iracing.upload.hint') }}</span>
    </div>

    <p v-if="saved" class="ui-alert ui-alert--success" role="status"><Check :size="18" />{{ t('iracing.upload.saved') }}</p>
    <p v-if="hasResults && !saved" class="ui-alert ui-alert--info"><AlertTriangle :size="18" />{{ t('iracing.upload.replaces') }}</p>

    <template v-if="!preview">
      <input class="staff-file" type="file" accept=".json,application/json" :aria-label="t('iracing.upload.file')" :disabled="reading || pending" @change="pickFile" />
      <p v-if="error" class="ui-alert" role="alert"><AlertTriangle :size="18" />{{ error }}</p>
      <p v-if="reading" class="up__note" role="status"><LoaderCircle class="up__spin" :size="16" />{{ t('iracing.upload.reading') }}</p>
      <div v-else-if="file" class="staff-actions">
        <button class="ui-btn ui-btn--outline" type="button" @click="loadPreview">{{ t('iracing.upload.retry') }}</button>
      </div>
    </template>

    <template v-else>
      <div class="up__file">
        <span><b>{{ file?.name }}</b><small>{{ eventLine }}</small></span>
        <button class="ui-btn ui-btn--outline ui-btn--sm" type="button" :disabled="saving" @click="dropFile">{{ t('iracing.upload.otherFile') }}</button>
      </div>
      <dl class="up__sum">
        <div><dt>{{ t('iracing.upload.cars') }}</dt><dd>{{ rows.length }}</dd></div>
        <div><dt>{{ t('iracing.upload.drivers') }}</dt><dd>{{ driverCount }}</dd></div>
        <div><dt>{{ t('iracing.upload.classes') }}</dt><dd>{{ preview.classes.length }}</dd></div>
        <div><dt>{{ t('iracing.upload.open') }}</dt><dd>{{ openCount }}</dd></div>
      </dl>

      <div v-if="warnings.length" class="up__part">
        <h3>{{ t('iracing.upload.warningsTitle') }}</h3>
        <ul v-flow class="up__warnings">
          <li v-for="(text, index) in warnings" :key="index"><AlertTriangle :size="17" aria-hidden="true" /><span>{{ text }}</span></li>
        </ul>
      </div>

      <div v-if="drivers.length" class="up__part">
        <div v-flow class="up__title">
          <h3>{{ t('iracing.upload.driversTitle', { count: drivers.length }) }}</h3>
          <button v-if="openDrivers > 1" class="ui-btn ui-btn--outline ui-btn--sm" type="button" :disabled="saving" @click="leaveOutRest">{{ t('iracing.upload.leaveOutRest', { count: openDrivers }) }}</button>
        </div>
        <p class="up__note">{{ t('iracing.upload.driversHint') }}</p>
        <div v-flow class="up__asks">
          <div v-for="driver in drivers" :key="driver.custId" v-flow class="up__ask" :class="`is-${driverState(driver)}`">
            <div v-flow>
              <strong>{{ driver.name }}<Check v-if="driverState(driver) === 'done'" :size="15" aria-hidden="true" /></strong>
              <small class="ui-num">ID {{ driver.custId }} · {{ driver.className }} · {{ lapsText(t, state.locale, driver.laps) }}</small>
            </div>
            <select class="ui-select" :value="pilotAnswers[driver.custId] || ''" :disabled="saving" :aria-label="t('iracing.upload.pilotFor', { name: driver.name })" @change="answerPilot(driver, $event.target.value)">
              <option value="">{{ t('iracing.upload.who') }}</option>
              <option :value="LEAVE_OUT">{{ t('iracing.upload.noProfile') }}</option>
              <optgroup v-for="group in candidateGroups(driver)" :key="group.label" :label="group.label">
                <option v-for="pilot in group.pilots" :key="pilot.user_id" :value="String(pilot.user_id)" :disabled="pilotTaken(pilot.user_id, driver.custId)">{{ candidateLabel(pilot, pilot.otherId) }}</option>
              </optgroup>
            </select>
            <div v-if="refused[driver.custId]" v-flow class="up__answer is-bad" role="alert">
              <p>{{ refused[driver.custId].message }}</p>
              <button v-if="refused[driver.custId].code === 'iracing_link_conflict'" class="ui-btn ui-btn--outline ui-btn--sm" type="button" :disabled="saving" @click="answerPilot(driver, pilotAnswers[driver.custId])">{{ t('iracing.upload.raceOnly') }}</button>
            </div>
            <p v-else-if="pilotAnswers[driver.custId]" class="up__answer">{{ answerNote(driver) }}</p>
          </div>
        </div>
      </div>

      <div v-if="crewRows.length" class="up__part">
        <h3>{{ t('iracing.upload.crewsTitle', { count: crewRows.length }) }}</h3>
        <p class="up__note">{{ t('iracing.upload.crewsHint') }}</p>
        <div v-flow class="up__asks">
          <div v-for="{ row, answered } in crewRows" :key="row.row_id" v-flow class="up__ask" :class="answered ? 'is-done' : 'is-open'">
            <div v-flow>
              <strong>{{ row.name }}<Check v-if="answered" :size="15" aria-hidden="true" /></strong>
              <small>{{ row.drivers.map((driver) => driver.name).join(', ') }} · {{ row.class_name }}</small>
            </div>
            <select class="ui-select" :value="crewAnswers[row.row_id] || String(row.crew?.id || '')" :disabled="saving" :aria-label="t('iracing.upload.crewFor', { name: row.name })" @change="answerCrew(row, $event.target.value)">
              <option value="">{{ t('iracing.upload.whichCrew') }}</option>
              <option :value="LEAVE_OUT">{{ t('iracing.upload.noCrew') }}</option>
              <option v-for="crew in preview.crew_candidates" :key="crew.crew_id" :value="String(crew.crew_id)" :disabled="crewTaken(crew.crew_id, row.row_id)">{{ crew.name }}</option>
            </select>
            <p v-if="crewAnswers[row.row_id] === LEAVE_OUT" class="up__answer">{{ t('iracing.upload.noCrewNote') }}</p>
          </div>
        </div>
      </div>

      <div v-flow class="up__part">
        <h3>{{ t('iracing.upload.previewTitle') }}</h3>
        <div v-flow class="up__tools">
          <SegmentedControl v-if="preview.classes.length > 1" v-model="classFilter" :options="classOptions" size="sm" :aria-label="t('iracing.upload.classes')" />
          <input v-model="search" class="ui-input" type="search" :placeholder="t('iracing.upload.search')" :aria-label="t('iracing.upload.search')" />
          <label v-if="drivers.length" class="ui-check"><input v-model="onlyUnknown" type="checkbox" />{{ t('iracing.upload.onlyUnknown') }}</label>
        </div>
        <div class="ui-table-wrap up__table" :class="{ 'is-all': showAll }" tabindex="0" role="region" :aria-label="t('iracing.upload.previewTitle')">
          <table class="ui-table">
            <thead>
              <tr>
                <th>{{ t('iracing.upload.place') }}</th>
                <th>{{ t('iracing.upload.drivers') }}</th>
                <th>{{ t('common.car') }}</th>
                <th class="is-num">{{ t('raceDetails.laps') }}</th>
                <th class="is-num">{{ t('iracing.upload.gap') }}</th>
                <th class="is-num">{{ t('raceDetails.bestLap') }}</th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="row in shownRows" :key="row.row_id">
                <td class="up__pos"><span class="ui-pos" :class="{ [`ui-pos--${row.position}`]: row.position <= 3 && !row.disqualified }">{{ row.position }}</span></td>
                <td class="up__who">
                  <strong v-if="preview.is_crew_event" class="up__crew">{{ row.crew?.name || row.name }}</strong>
                  <span v-for="driver in row.drivers" :key="driver.cust_id" class="up__driver">
                    {{ driver.name }}
                    <template v-if="driver.user && siteName(driver) !== driver.name"> → {{ siteName(driver) }}{{ ' ' }}</template>
                    <i v-if="!driver.user">{{ t(pilotAnswers[driver.cust_id] === LEAVE_OUT ? 'iracing.upload.leftOut' : 'iracing.upload.unknown') }}</i>
                    <i v-else-if="!driver.registered">{{ t('iracing.upload.notRegistered') }}</i>
                  </span>
                </td>
                <td class="up__car"><span v-if="preview.classes.length > 1" class="ui-chip">{{ row.class_name }}</span> {{ row.car_model }}</td>
                <td class="up__laps is-num">{{ row.lap_count }}</td>
                <td class="up__gap is-num">{{ gapLabel(row) }}</td>
                <td class="up__best is-num">{{ timeLabel(row.best_lap_ms) }}</td>
              </tr>
              <tr v-if="!shownRows.length" class="up__empty"><td colspan="6">{{ t('iracing.upload.nothing') }}</td></tr>
            </tbody>
          </table>
        </div>
        <button v-if="!showAll && shownRows.length > PHONE_ROWS" class="ui-btn ui-btn--outline ui-btn--sm up__more" type="button" @click="showAll = true">{{ t('iracing.upload.showAll', { count: shownRows.length }) }}</button>
      </div>

      <p v-if="error" class="ui-alert" role="alert"><AlertTriangle :size="18" />{{ error }}</p>
      <div v-if="error" class="staff-actions">
        <button class="ui-btn ui-btn--outline" type="button" :disabled="reading || saving" @click="loadPreview">{{ t('iracing.upload.retry') }}</button>
      </div>
      <div class="up__foot">
        <span role="status">{{ openCount ? t('iracing.upload.left', { count: openCount }) : t('iracing.upload.ready') }}</span>
        <button class="ui-btn ui-btn--primary" type="button" :disabled="Boolean(openCount) || reading || saving || pending" @click="save">
          <LoaderCircle v-if="reading || saving" class="up__spin" :size="16" /><Save v-else :size="16" />{{ t('iracing.upload.save') }}
        </button>
      </div>
    </template>
  </section>
</template>

<style scoped>
.staff-block > * {
  min-width: 0;
}

.staff-block__head strong {
  display: inline-flex;
  align-items: center;
  gap: 7px;
}

.up__file {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 8px 14px;
}

.up__file span {
  display: grid;
  gap: 2px;
  min-width: 0;
  overflow-wrap: anywhere;
}

.up__file small,
.up__note {
  color: var(--c-text-3);
  font-size: 13px;
}

.up__note {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 0;
  line-height: 1.45;
}

.up__sum {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 1px;
  margin: 0;
  overflow: hidden;
  border: 1px solid var(--c-line);
  border-radius: var(--r-md);
  background: var(--c-line);
}

.up__sum div {
  padding: 12px 14px;
  background: var(--c-surface-solid);
}

.up__sum dt {
  color: var(--c-text-3);
  font-size: 12.5px;
}

.up__sum dd {
  margin: 2px 0 0;
  font: 700 20px var(--font-mono);
}

.up__part {
  display: grid;
  gap: 12px;
}

.up__part > * {
  min-width: 0;
}

.up__part h3 {
  margin: 8px 0 0;
  font: 700 15px/1.35 var(--font-body);
}

/* The answer for everybody stands at the top: a big grid has dozens of guests below. */
.up__title {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  justify-content: space-between;
  gap: 8px 16px;
}

.up__warnings {
  display: grid;
  gap: 8px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.up__warnings li {
  display: flex;
  gap: 10px;
  color: var(--c-text-2);
  font-size: 14px;
}

.up__warnings span {
  min-width: 0;
  overflow-wrap: anywhere;
}

.up__warnings svg {
  flex: none;
  margin-top: 2px;
  color: var(--bm-amber);
}

.up__asks {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(min(100%, 460px), 1fr));
  gap: 8px;
}

.up__ask {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  align-content: center;
  align-items: center;
  gap: 8px 14px;
  padding: 10px 10px 10px 14px;
  border: 1px solid var(--c-line);
  border-radius: var(--r-md);
  background: var(--c-surface-solid);
  transition: border-color var(--dur-2) var(--ease-out);
}

.up__ask .ui-select {
  min-height: 42px;
  border-radius: var(--r-sm);
  font-size: 14px;
}

.up__ask.is-done {
  border-color: color-mix(in srgb, var(--bm-green) 40%, transparent);
}

.up__ask.is-refused {
  border-color: color-mix(in srgb, var(--bm-red) 45%, transparent);
}

.up__ask strong {
  display: block;
  overflow-wrap: anywhere;
  font-size: 14.5px;
}

.up__ask strong svg {
  margin-left: 6px;
  color: var(--bm-green);
  vertical-align: -2px;
}

.up__ask small,
.up__answer {
  color: var(--c-text-3);
  font-size: 12.5px;
}

.up__answer {
  grid-column: 1 / -1;
  margin: 0;
}

.up__answer.is-bad {
  display: grid;
  justify-items: start;
  gap: 10px;
}

.up__answer.is-bad p {
  margin: 0;
  color: color-mix(in srgb, var(--bm-red) 80%, var(--c-text));
}

.up__tools {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 12px;
}

.up__tools > * {
  max-width: 100%;
}

.up__tools .ui-input {
  flex: 1 1 200px;
  width: auto;
}

.up__table {
  max-height: 480px;
  overflow: auto;
}

.up__crew,
.up__driver {
  display: block;
}

.up__driver i {
  color: color-mix(in srgb, var(--bm-amber) 60%, var(--c-text));
  font-style: normal;
  font-weight: 600;
  white-space: nowrap;
}

/* One width for every class, so the cars stand in a column. */
.up__car .ui-chip {
  justify-content: center;
  min-width: 56px;
  margin-right: 6px;
}

.up__more {
  display: none;
}

.up__foot {
  position: sticky;
  bottom: calc(var(--tabbar-h) + 12px);
  z-index: 5;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 10px 16px;
  padding: 12px 14px;
  border: 1px solid var(--c-line-strong);
  border-radius: var(--r-lg);
  background: var(--c-elevated);
  box-shadow: var(--shadow-2);
}

.up__spin {
  animation: up-spin 900ms linear infinite;
}

@keyframes up-spin {
  to {
    transform: rotate(360deg);
  }
}

/* On a phone every car is a card, and only the first ones are open. */
@media (max-width: 680px) {
  .up__sum {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .up__ask {
    grid-template-columns: minmax(0, 1fr);
  }

  .up__more {
    display: flex;
  }

  /* iOS zooms the page into any field under 16px. */
  .up__ask .ui-select {
    min-height: 44px;
    font-size: 16px;
  }

  .up__foot .ui-btn {
    flex: 1 1 100%;
  }

  .up__table {
    max-height: none;
    overflow: visible;
    border: 0;
    background: none;
  }

  .up__table:not(.is-all) tbody tr:nth-child(n + 9) {
    display: none;
  }

  .up__table .ui-table,
  .up__table tbody {
    display: block;
  }

  .up__table thead,
  .up__table .up__laps,
  .up__table .up__best {
    display: none;
  }

  .up__table tr {
    display: grid;
    grid-template-columns: auto minmax(0, 1fr) auto;
    gap: 4px 10px;
    margin-bottom: 6px;
    padding: 10px 12px;
    border: 1px solid var(--c-line);
    border-radius: var(--r-md);
    background: var(--c-surface-solid);
  }

  .up__table td {
    padding: 0;
    border: 0;
    overflow-wrap: anywhere;
  }

  .up__table .up__car {
    grid-column: 2 / -1;
    color: var(--c-text-3);
    font-size: 13px;
  }

  .up__table .up__gap {
    grid-row: 1;
    grid-column: 3;
  }

  .up__table .up__empty td {
    grid-column: 1 / -1;
  }
}
</style>
