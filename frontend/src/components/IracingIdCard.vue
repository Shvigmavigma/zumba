<script setup>
// The pilot's iRacing Customer ID in the profile editor. It is saved with the
// rest of the form; the confirmed ID stays valid while a new one is reviewed.
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { AlertCircle, Clock3, ExternalLink, Pencil } from 'lucide-vue-next'
import FormField from '../ui/FormField.vue'
import { pinned } from '../ui/motion/pin'
import { IRACING_ID_PATTERN, iracingIdIsValid, iracingIdState } from '../iracing'

const props = defineProps({ user: { type: Object, required: true } })
const value = defineModel({ type: String, default: '' })
const { t } = useI18n()

const HELP_URL = 'https://support.iracing.com/support/solutions/articles/31000172383-how-do-i-change-my-display-name'
const TONES = { empty: '', pending: 'ui-chip--amber', confirmed: 'ui-chip--green', rejected: 'ui-chip--red' }

const id = computed(() => iracingIdState(props.user))
const shown = computed(() => id.value.confirmed || id.value.pending)
const editing = ref(false)
const error = computed(() => (iracingIdIsValid(value.value) ? '' : t('iracing.id.invalid')))
let before = ''

// A save brings a fresh profile: the card goes back to showing the number.
watch(() => props.user, () => { editing.value = false })

function edit() {
  before = value.value
  editing.value = true
}

function keep() {
  value.value = before
  editing.value = false
}
</script>

<template>
  <section v-flow id="iracing" class="ir ui-card" aria-labelledby="iracing-id-title">
    <header class="ui-card__head">
      <div class="ui-card__title"><h2 id="iracing-id-title">{{ t('iracing.id.title') }}</h2></div>
      <span class="ui-chip" :class="TONES[id.status]">{{ t(`iracing.id.status.${id.status}`) }}</span>
    </header>
    <p v-if="!shown" class="ir__lead">{{ t('iracing.id.lead') }}</p>

    <div v-if="id.rejected" class="ui-alert" role="alert">
      <AlertCircle :size="18" />
      <span class="ir__reason">
        <b>{{ id.confirmed ? t('iracing.id.rejectedReplacement', { rejected: id.rejected, confirmed: id.confirmed }) : t('iracing.id.rejected', { rejected: id.rejected }) }}</b>
        <span v-if="id.reason">{{ id.reason }}</span>
      </span>
    </div>

    <Transition name="ui-swap" v-bind="pinned">
    <div v-if="shown && !editing" class="ir__current ui-sunken">
      <div>
        <span class="ir__number">{{ shown }}</span>
        <span class="ir__note">{{ t('iracing.id.privacy') }}</span>
      </div>
      <button class="ui-btn ui-btn--outline ui-btn--sm" type="button" @click="edit"><Pencil :size="15" />{{ t('iracing.id.change') }}</button>
    </div>
    <div v-else class="ir__cols">
      <div v-flow class="ir__field">
        <FormField v-slot="{ id: fieldId, describedBy, invalid }" :label="t('iracing.id.label')" :hint="shown ? t('iracing.id.clearHint') : t('iracing.id.privacy')" :error="error" :optional-label="t('profileEdit.optional')">
          <input
            :id="fieldId"
            :value="value"
            class="ui-input ui-mono"
            inputmode="numeric"
            autocomplete="off"
            :pattern="IRACING_ID_PATTERN"
            :placeholder="t('iracing.id.placeholder')"
            :title="t('iracing.id.invalid')"
            :aria-describedby="describedBy"
            :aria-invalid="invalid"
            @input="value = $event.target.value.trim()"
          />
        </FormField>
        <button v-if="editing" class="ui-btn ui-btn--ghost ui-btn--sm" type="button" @click="keep">{{ t('iracing.id.keep') }}</button>
      </div>
      <div class="ir__where">
        <b>{{ t('iracing.id.where') }}</b>
        <p>{{ t('iracing.id.whereSim') }}</p>
        <p>{{ t('iracing.id.whereSite') }}</p>
        <a class="ui-link" :href="HELP_URL" target="_blank" rel="noopener noreferrer">{{ t('iracing.id.whereLink') }} <ExternalLink :size="13" /></a>
      </div>
    </div>
    </Transition>

    <p v-if="id.removing" class="ui-alert ui-alert--info"><Clock3 :size="17" />{{ t('iracing.id.removing', { confirmed: id.confirmed }) }}</p>
    <p v-else-if="id.pending" class="ui-alert ui-alert--info"><Clock3 :size="17" />{{ id.confirmed ? t('iracing.id.replacing', { pending: id.pending, confirmed: id.confirmed }) : t('iracing.id.pending') }}</p>
  </section>
</template>

<style scoped>
.ir {
  scroll-margin-top: calc(var(--header-h) + 16px);
}

.ir__lead {
  max-width: 68ch;
  margin: 0;
  color: var(--c-text-2);
  font-size: 13.5px;
}

.ir__current {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 14px 16px;
}

.ir__number {
  font-family: var(--font-mono);
  font-size: 24px;
  font-weight: 700;
}

.ir__note {
  display: block;
  color: var(--c-text-3);
  font-size: 12.5px;
}

.ir__cols {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  gap: 20px;
}

.ir__field {
  display: grid;
  align-content: start;
  justify-items: start;
  gap: 8px;
}

.ir__field > :first-child {
  width: 100%;
}

.ir__where {
  display: grid;
  align-content: start;
  justify-items: start;
  gap: 8px;
  color: var(--c-text-2);
  font-size: 13.5px;
}

.ir__where b {
  color: var(--c-text);
  font-weight: 600;
}

.ir__where p {
  margin: 0;
}

.ir__reason {
  display: grid;
  gap: 4px;
  min-width: 0;
  overflow-wrap: anywhere;
}

@media (max-width: 720px) {
  .ir__cols {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
