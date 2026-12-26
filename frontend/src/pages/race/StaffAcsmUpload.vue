<script setup>
// Staff: results of a solo or team Assetto Corsa race from the JSON files of
// Assetto Corsa Server Manager. Drivers are found by Steam ID; those the site
// does not know stay in the results without a profile and are named here.
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { AlertTriangle, FileJson } from 'lucide-vue-next'

const props = defineProps({
  race: { type: Object, required: true },
  pending: { type: Boolean, default: false }
})
const emit = defineEmits(['upload'])
const { t } = useI18n()

const qualificationFile = ref(null)
const raceFile = ref(null)

const unmatched = computed(() => {
  const results = props.race.results
  if (!['acsm', 'acsm_team'].includes(results?.format)) return ''
  const owner = results.format === 'acsm_team' ? 'team_id' : 'user_id'
  return (results.rows || []).filter((row) => !row[owner]).map((row) => row.driver_name || row.player_id || '—').join(', ')
})
</script>

<template>
  <form v-flow class="staff-block" @submit.prevent="emit('upload', { qualification: qualificationFile, race: raceFile })">
    <div class="staff-block__head">
      <strong><FileJson :size="15" /> {{ t('crews.results.acsmTitle') }}</strong>
      <span>{{ t(race.is_team_event ? 'racePage.staff.acsm.teamHint' : 'racePage.staff.acsm.hint') }}</span>
    </div>
    <div v-flow class="results-form__files">
      <label v-if="race.has_qualification" class="results-form__file">
        <span class="ui-label">{{ t('raceDetails.qualificationResultsJson') }} · {{ t('crews.results.optional') }}</span>
        <input class="staff-file" type="file" accept=".json,application/json" @change="qualificationFile = $event.target.files?.[0] || null" />
      </label>
      <label class="results-form__file">
        <span class="ui-label">{{ t('raceDetails.raceResultsJson') }}</span>
        <input class="staff-file" type="file" accept=".json,application/json" required @change="raceFile = $event.target.files?.[0] || null" />
      </label>
    </div>
    <p v-if="unmatched" class="ui-alert ui-alert--info" role="status"><AlertTriangle :size="18" />{{ t(race.is_team_event ? 'racePage.staff.acsm.unmatchedTeams' : 'racePage.staff.acsm.unmatched', { names: unmatched }) }}</p>
    <div class="staff-actions">
      <button class="ui-btn ui-btn--primary" type="submit" :disabled="pending"><FileJson :size="16" />{{ t('crews.results.upload') }}</button>
    </div>
  </form>
</template>

<style scoped>
.results-form__files {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(240px, 1fr));
  gap: 12px;
}

.results-form__file {
  display: grid;
  gap: 8px;
}
</style>
