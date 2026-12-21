<script setup>
// Finds a pilot of any team by name, nickname, login or number and hands the
// chosen one to the parent. Pilots already picked or already in the crew are
// left out of the list.
import { onBeforeUnmount, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { Search, UserPlus } from 'lucide-vue-next'
import { api } from '../../api'
import UserAvatar from '../UserAvatar.vue'
import { formatPilotNumber } from '../../pilotDisplay'
import { crewPilotName } from '../../crews'

const props = defineProps({
  excludeIds: { type: Array, default: () => [] },
  disabled: { type: Boolean, default: false },
  label: { type: String, default: '' },
  game: { type: String, default: 'ACC' }
})
const emit = defineEmits(['pick'])
const { t } = useI18n()

const SEARCH_DELAY_MS = 240
const query = ref('')
const results = ref([])
const loading = ref(false)
let timer = null
let requestId = 0

async function search(text) {
  const current = ++requestId
  if (!text) {
    results.value = []
    loading.value = false
    return
  }
  loading.value = true
  try {
    const params = new URLSearchParams({ search: text, limit: '8', rating_game: props.game || 'ACC' })
    const pilots = await api(`/users/pilots?${params.toString()}`)
    if (current === requestId) results.value = pilots
  } catch {
    if (current === requestId) results.value = []
  } finally {
    if (current === requestId) loading.value = false
  }
}

watch(query, (value) => {
  clearTimeout(timer)
  timer = setTimeout(() => search(value.trim()), SEARCH_DELAY_MS)
})
onBeforeUnmount(() => clearTimeout(timer))

function visible(pilot) {
  return !props.excludeIds.map(Number).includes(Number(pilot.id))
}

function pick(pilot) {
  emit('pick', pilot)
  query.value = ''
  results.value = []
}
</script>

<template>
  <div class="picker">
    <label class="picker__field">
      <span class="ui-label">{{ label || t('crews.picker.label') }}</span>
      <span class="picker__control">
        <Search :size="16" aria-hidden="true" />
        <input v-model="query" class="ui-input" type="search" :placeholder="t('crews.picker.placeholder')" :disabled="disabled" autocomplete="off" />
      </span>
    </label>
    <p v-if="loading" class="ui-faint picker__note">{{ t('ui.common.loading') }}</p>
    <p v-else-if="query.trim() && !results.filter(visible).length" class="ui-faint picker__note">{{ t('crews.picker.nothing') }}</p>
    <Transition name="ui-pop">
    <ul v-if="results.filter(visible).length" class="picker__list">
      <li v-for="pilot in results.filter(visible)" :key="pilot.id">
        <button class="picker__item" type="button" :disabled="disabled" @click="pick(pilot)">
          <UserAvatar mini :src="pilot.avatar_url" :color="pilot.avatar_color" :label="crewPilotName(pilot)" />
          <span class="picker__name">{{ crewPilotName(pilot) }}</span>
          <span class="ui-faint ui-num">#{{ formatPilotNumber(pilot.pilot_number) }}</span>
          <span v-if="pilot.team_name" class="ui-faint picker__team">{{ pilot.team_abbreviation || pilot.team_name }}</span>
          <UserPlus :size="16" class="picker__add" aria-hidden="true" />
        </button>
      </li>
    </ul>
    </Transition>
  </div>
</template>

<style scoped>
.picker {
  display: grid;
  gap: 8px;
}

.picker__field {
  display: grid;
  gap: 6px;
}

.picker__control {
  position: relative;
  display: block;
}

.picker__control svg {
  position: absolute;
  top: 50%;
  left: 12px;
  color: var(--c-text-3);
  transform: translateY(-50%);
  pointer-events: none;
}

.picker__control .ui-input {
  width: 100%;
  padding-left: 36px;
}

.picker__note {
  margin: 0;
  font-size: 13px;
}

.picker__list {
  transform-origin: top center;
  display: grid;
  gap: 4px;
  margin: 0;
  padding: 4px;
  border: 1px solid var(--c-line);
  border-radius: var(--r-md);
  background: var(--c-sunken);
  list-style: none;
}

.picker__item {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr) auto auto auto;
  align-items: center;
  gap: 8px;
  width: 100%;
  padding: 6px 8px;
  border: 0;
  border-radius: var(--r-sm);
  background: transparent;
  color: var(--c-text);
  cursor: pointer;
  font: inherit;
  font-size: 14px;
  text-align: left;
  transition: background-color var(--dur-1) var(--ease-out);
}

.picker__item:hover,
.picker__item:focus-visible {
  background: var(--c-blue-soft);
}

.picker__name {
  overflow: hidden;
  font-weight: 600;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.picker__team {
  font-size: 12px;
}

.picker__add {
  color: var(--c-accent-text);
}
</style>
