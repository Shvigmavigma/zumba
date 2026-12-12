<script setup>
// Under a datetime-local input that is read in the pilot's chosen zone: says
// when the typed time falls into a DST gap, and lets the user pick which of
// the two occurrences of a repeated (fall-back) time is meant.
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { dateTimeInputState } from '../timezone'

const props = defineProps({
  wall: { type: String, default: '' },
  zone: { type: String, required: true },
  original: { type: String, default: '' },
  choice: { type: String, default: null }
})
const emit = defineEmits(['update:choice'])
const { t } = useI18n()

const info = computed(() => (props.wall
  ? dateTimeInputState(props.wall, props.zone, { original: props.original || undefined, choice: props.choice || undefined })
  : { candidates: [], choice: null, status: 'empty' }))

function offsetOf(iso) {
  const [date, time] = props.wall.split('T')
  const wallMs = Date.parse(`${date}T${time}:00Z`)
  const minutes = Math.round((wallMs - Date.parse(iso)) / 60000)
  const sign = minutes < 0 ? '-' : '+'
  const abs = Math.abs(minutes)
  const hours = String(Math.floor(abs / 60)).padStart(2, '0')
  const rest = abs % 60
  return `UTC${sign}${hours}${rest ? `:${String(rest).padStart(2, '0')}` : ''}`
}
</script>

<template>
  <p v-if="info.status === 'gap'" class="zoned-note zoned-note--error" role="alert">{{ t('formTime.gap') }}</p>
  <div v-else-if="info.status === 'ambiguous'" class="zoned-note" role="group" :aria-label="t('formTime.ambiguous')">
    <p>{{ t('formTime.ambiguous') }}</p>
    <div class="zoned-note__choices">
      <button
        v-for="(item, index) in info.candidates"
        :key="item"
        type="button"
        class="zoned-note__choice"
        :aria-pressed="info.choice === item"
        @click="emit('update:choice', item)"
      >
        {{ t(index === 0 ? 'formTime.first' : 'formTime.second', { offset: offsetOf(item) }) }}
      </button>
    </div>
  </div>
</template>

<style scoped>
.zoned-note {
  margin: 6px 0 0;
  font-size: 0.8125rem;
  line-height: 1.4;
  color: var(--muted);
}

.zoned-note p { margin: 0; }

.zoned-note--error { color: var(--danger); }

.zoned-note__choices {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 6px;
}

.zoned-note__choice {
  padding: 4px 10px;
  border: 1px solid var(--border);
  border-radius: 999px;
  background: transparent;
  color: inherit;
  font: inherit;
  cursor: pointer;
}

.zoned-note__choice[aria-pressed='true'] {
  border-color: var(--accent);
  background: color-mix(in srgb, var(--accent) 18%, transparent);
}
</style>
