<script setup>
// Staff: results of a crew race. A session file (ACC, or ACSM for Assetto
// Corsa) gives each crew its place and each driver the laps they drove; by
// hand, staff enter the crew's time and laps and the laps of every driver.
// Places come from laps and time on the server, as in a solo race; how much
// of the rating a driver earns comes from the laps they drove.
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { FileJson, Save } from 'lucide-vue-next'
import { api } from '../../api'
import { crewPilotName } from '../../crews'
import { formatPilotNumber } from '../../pilotDisplay'
import { formatDuration, parseDurationMs } from './raceFormat'

const props = defineProps({
  race: { type: Object, required: true },
  pending: { type: Boolean, default: false }
})
const emit = defineEmits(['updated', 'error'])
const { t } = useI18n()

const busy = ref(false)
const qualificationFile = ref(null)
const raceFile = ref(null)
const rows = ref([])

const usesAcc = computed(() => props.race.game === 'ACC')
const usesAcsm = computed(() => props.race.game === 'AC')
const withQualification = computed(() => Boolean(props.race.has_qualification))
const crews = computed(() => props.race.crew_entries || [])

function storedRow(crewId) {
  const stored = Array.isArray(props.race.results) ? props.race.results : props.race.results?.rows || []
  return stored.find((row) => Number(row.crew_id) === Number(crewId)) || null
}

function timeDraft(value) {
  return Number(value) > 0 ? formatDuration(Number(value)) : ''
}

function fillRows() {
  rows.value = crews.value.map((crew) => {
    const stored = storedRow(crew.id)
    const storedDrivers = new Map((stored?.drivers || []).map((driver) => [Number(driver.user_id), driver]))
    return {
      crew_id: crew.id,
      name: crew.name,
      race_number: crew.race_number,
      finish: timeDraft(stored?.finish_ms),
      laps: stored?.lap_count ?? '',
      best: timeDraft(stored?.best_lap_ms),
      quali: timeDraft(stored?.qualification_best_lap_ms),
      drivers: crew.drivers.map((driver) => ({
        user_id: driver.user_id,
        name: crewPilotName(driver, `#${driver.user_id}`),
        laps: storedDrivers.get(Number(driver.user_id))?.laps ?? ''
      }))
    }
  })
}

watch(() => [props.race.id, props.race.updated_at, crews.value.length], fillRows, { immediate: true })

async function readJson(file) {
  if (!file) throw new Error(t('raceDetails.resultsFileRequired'))
  const buffer = await file.arrayBuffer()
  const bytes = new Uint8Array(buffer)
  const isUtf16 = (bytes[0] === 0xff && bytes[1] === 0xfe) || bytes.slice(0, 40).some((byte, index) => index % 2 === 1 && byte === 0)
  return JSON.parse(new TextDecoder(isUtf16 ? 'utf-16le' : 'utf-8').decode(buffer).replace(/^\uFEFF/, ''))
}

async function run(action) {
  busy.value = true
  try {
    emit('updated', await action())
  } catch (err) {
    emit('error', err.message)
  } finally {
    busy.value = false
  }
}

function uploadFiles() {
  return run(async () => {
    const qualification = qualificationFile.value ? await readJson(qualificationFile.value) : null
    if (usesAcc.value && withQualification.value && !qualification) throw new Error(t('raceDetails.resultsFileRequired'))
    const body = { qualification_results: qualification, race_results: await readJson(raceFile.value) }
    return api(`/races/${props.race.id}/results/${usesAcc.value ? 'acc' : 'acsm'}`, { method: 'POST', body })
  })
}

function lapsValue(value) {
  const number = Number(String(value ?? '').trim() || 0)
  if (!Number.isInteger(number) || number < 0) throw new Error(t('crews.results.badLaps'))
  return number
}

function uploadManual() {
  return run(() => {
    const invalid = t('raceDetails.invalidTime')
    const body = {
      rows: rows.value
        .filter((row) => String(row.finish).trim() || String(row.laps).trim())
        .map((row) => ({
          crew_id: row.crew_id,
          finish_ms: parseDurationMs(row.finish, false, invalid),
          lap_count: lapsValue(row.laps),
          best_lap_ms: parseDurationMs(row.best, false, invalid),
          qualification_best_lap_ms: withQualification.value ? parseDurationMs(row.quali, false, invalid) : null,
          drivers: row.drivers.map((driver) => ({ user_id: driver.user_id, laps: lapsValue(driver.laps) }))
        }))
    }
    if (!body.rows.length) throw new Error(t('crews.results.empty'))
    return api(`/races/${props.race.id}/results/crews/manual`, { method: 'POST', body })
  })
}
</script>

<template>
  <form v-if="usesAcc || usesAcsm" class="staff-block" @submit.prevent="uploadFiles">
    <div class="staff-block__head">
      <strong><FileJson :size="15" /> {{ usesAcc ? t('raceDetails.uploadAccResults') : t('crews.results.acsmTitle') }}</strong>
      <span>{{ usesAcc ? t('crews.results.accHint') : t('crews.results.acsmHint') }}</span>
    </div>
    <div v-flow class="crew-results__files">
      <label v-if="withQualification" class="crew-results__file">
        <span class="ui-label">{{ t('raceDetails.qualificationResultsJson') }}<template v-if="usesAcsm"> · {{ t('crews.results.optional') }}</template></span>
        <input class="staff-file" type="file" accept=".json,application/json" :required="usesAcc" @change="qualificationFile = $event.target.files?.[0] || null" />
      </label>
      <label class="crew-results__file">
        <span class="ui-label">{{ t('raceDetails.raceResultsJson') }}</span>
        <input class="staff-file" type="file" accept=".json,application/json" required @change="raceFile = $event.target.files?.[0] || null" />
      </label>
    </div>
    <div class="staff-actions">
      <button class="ui-btn ui-btn--primary" type="submit" :disabled="busy || pending"><FileJson :size="16" />{{ t('crews.results.upload') }}</button>
    </div>
  </form>

  <form v-flow class="staff-block" @submit.prevent="uploadManual">
    <div class="staff-block__head">
      <strong>{{ t('crews.results.manualTitle') }}</strong>
      <span>{{ t('crews.results.manualHint') }} {{ t('racePage.staff.timeFormat') }}</span>
    </div>
    <p v-if="!rows.length" class="ui-faint">{{ t('crews.results.noCrews') }}</p>
    <div v-for="row in rows" :key="row.crew_id" class="crew-results__crew">
      <strong class="crew-results__name"><span class="ui-num">#{{ formatPilotNumber(row.race_number) }}</span> {{ row.name }}</strong>
      <div class="crew-results__grid" :class="{ 'has-quali': withQualification }">
        <label><span class="ui-label">{{ t('crews.results.finish') }}</span><input v-model="row.finish" class="ui-input ui-num" placeholder="1:02:03.456" /></label>
        <label><span class="ui-label">{{ t('crews.results.laps') }}</span><input v-model="row.laps" class="ui-input ui-num" inputmode="numeric" /></label>
        <label><span class="ui-label">{{ t('crews.results.best') }}</span><input v-model="row.best" class="ui-input ui-num" placeholder="1:45.123" /></label>
        <label v-if="withQualification"><span class="ui-label">{{ t('crews.results.quali') }}</span><input v-model="row.quali" class="ui-input ui-num" placeholder="1:44.987" /></label>
      </div>
      <ul v-flow class="crew-results__drivers">
        <li v-for="driver in row.drivers" :key="driver.user_id">
          <span>{{ driver.name }}</span>
          <label class="crew-results__driver-laps"><span class="ui-faint">{{ t('crews.results.driverLaps') }}</span><input v-model="driver.laps" class="ui-input ui-num" inputmode="numeric" :aria-label="`${driver.name}: ${t('crews.results.driverLaps')}`" /></label>
        </li>
      </ul>
    </div>
    <p class="ui-faint crew-results__note">{{ t('crews.results.shareNote') }}</p>
    <div class="staff-actions">
      <button class="ui-btn ui-btn--primary" type="submit" :disabled="busy || pending || !rows.length"><Save :size="16" />{{ t('crews.results.save') }}</button>
    </div>
  </form>
</template>

<style scoped>
.crew-results__files {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
  gap: 12px;
}

.crew-results__file,
.crew-results__grid label {
  display: grid;
  gap: 6px;
}

.crew-results__crew {
  display: grid;
  gap: 8px;
  padding: 12px;
  border: 1px solid var(--c-line);
  border-radius: var(--r-md);
}

.crew-results__name {
  font-size: 14px;
}

.crew-results__grid {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
}

.crew-results__grid.has-quali {
  grid-template-columns: repeat(4, minmax(0, 1fr));
}

.crew-results__drivers {
  display: grid;
  gap: 4px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.crew-results__drivers li {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  font-size: 14px;
}

.crew-results__driver-laps {
  display: inline-flex;
  align-items: center;
  gap: 8px;
}

.crew-results__driver-laps .ui-input {
  width: 80px;
}

.crew-results__note {
  margin: 0;
  font-size: 13px;
}

@media (max-width: 640px) {
  .crew-results__grid,
  .crew-results__grid.has-quali {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
