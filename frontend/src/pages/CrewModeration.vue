<script setup>
// Staff: crews waiting for moderation, and the ones already decided. Approval
// sends the crew's invitations; a rejection needs a reason, which the creator
// receives in their notification.
import { computed, onMounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { AlertTriangle, Check, ExternalLink, ShieldCheck, X } from 'lucide-vue-next'
import CrewCard from '../components/crews/CrewCard.vue'
import EmptyState from '../ui/EmptyState.vue'
import { pinned } from '../ui/motion/pin'
import PageHeader from '../ui/PageHeader.vue'
import SegmentedControl from '../ui/SegmentedControl.vue'
import { crewApi, crewPilotName } from '../crews'
import { formatInTimeZone } from '../timezone'
import { refreshModerationCounts } from '../moderationCounts'

// Inside the moderation page the title and tabs come from it.
defineProps({ embedded: { type: Boolean, default: false } })

const REASON_MIN = 3
const REASON_MAX = 500
const { t } = useI18n()
const status = ref('pending')
const crews = ref([])
const loading = ref(true)
const error = ref('')
const notice = ref('')
const busyId = ref(null)
const rejectingId = ref(null)
const reason = ref('')

const statusOptions = computed(() => [
  { value: 'pending', label: t('crews.status.pending') },
  { value: 'approved', label: t('crews.status.approved') },
  { value: 'rejected', label: t('crews.status.rejected') }
])
const reasonError = computed(() => (reason.value.trim().length < REASON_MIN ? t('crews.moderation.reasonShort', { min: REASON_MIN }) : ''))
// Shown only once something is typed: the reject button stays disabled until the reason is long enough.
const visibleReasonError = computed(() => (reason.value.trim() ? reasonError.value : ''))

async function load() {
  loading.value = true
  error.value = ''
  try {
    crews.value = await crewApi.moderation(status.value)
  } catch (err) {
    error.value = err.message
  } finally {
    loading.value = false
  }
}

function setStatus(value) {
  status.value = value
  rejectingId.value = null
  load()
}

function eventLink(crew) {
  if (!crew.event) return null
  return crew.event.kind === 'championship' ? `/championships?id=${crew.event.id}` : `/races/${crew.event.id}`
}

function when(value) {
  return formatInTimeZone(value, { day: 'numeric', month: 'long', hour: '2-digit', minute: '2-digit' })
}

function creatorName(crew) {
  return crewPilotName(crew.members.find((member) => member.is_creator)?.user, '—')
}

function historyLabel(crew, entry) {
  const member = crew.members.find((item) => item.user_id === entry.user_id)
  const pilot = entry.user_id ? crewPilotName(member?.user, `#${entry.user_id}`) : ''
  return t(`crews.history.${entry.action}`, {
    name: entry.name || '',
    old_name: entry.old_name || '',
    reason: entry.reason || '',
    car_model: entry.car_model || '',
    race_number: entry.race_number ?? '',
    pilot
  })
}

async function act(crew, action, success) {
  busyId.value = crew.id
  error.value = ''
  notice.value = ''
  try {
    await action()
    crews.value = crews.value.filter((item) => item.id !== crew.id)
    refreshModerationCounts()
    notice.value = success
    rejectingId.value = null
    reason.value = ''
  } catch (err) {
    error.value = err.message
  } finally {
    busyId.value = null
  }
}

function approve(crew) {
  return act(crew, () => crewApi.approve(crew.id), t('crews.moderation.approved', { name: crew.display_name }))
}

function startReject(crew) {
  rejectingId.value = crew.id
  reason.value = ''
}

function reject(crew) {
  if (reasonError.value) return
  return act(crew, () => crewApi.reject(crew.id, reason.value.trim()), t('crews.moderation.rejected', { name: crew.display_name }))
}

onMounted(load)
</script>

<template>
  <div v-flow class="crew-mod" :class="embedded ? 'crew-mod--embedded' : 'ui-page ui-shell'">
    <PageHeader v-if="!embedded" :eyebrow="t('crews.moderation.eyebrow')" :title="t('crews.moderation.title')" :lead="t('crews.moderation.lead')" />
    <p v-else class="ui-faint crew-mod__lead">{{ t('crews.moderation.lead') }}</p>

    <SegmentedControl :model-value="status" :options="statusOptions" :size="embedded ? 'sm' : undefined" :aria-label="t('crews.moderation.filterAria')" @update:model-value="setStatus" />

    <Transition name="ui-swap" v-bind="pinned"><p v-if="error" class="ui-alert" role="alert"><AlertTriangle :size="18" />{{ error }}</p></Transition>
    <Transition name="ui-swap" v-bind="pinned"><p v-if="notice" class="ui-alert ui-alert--success" role="status"><Check :size="18" />{{ notice }}</p></Transition>

    <Transition name="ui-swap" v-bind="pinned"><EmptyState v-if="loading" loading :title="t('ui.common.loading')" /></Transition>
    <!-- The list stays mounted, so the last card still leaves with its animation before the empty state shows. -->
    <Transition name="crew-mod-empty" v-bind="pinned"><EmptyState v-if="!loading && !crews.length" :key="status" :icon="ShieldCheck" :title="t('crews.moderation.empty')" /></Transition>

    <Transition name="ui-swap" v-bind="pinned">
    <TransitionGroup v-if="!loading" :key="status" tag="div" name="ui-list" class="crew-mod__list">
      <CrewCard v-for="crew in crews" :key="crew.id" :crew="crew" :max-pilots="crew.event?.crew_max_pilots || 0" show-status>
        <dl class="crew-mod__facts">
          <div>
            <dt>{{ t('crews.moderation.event') }}</dt>
            <dd>
              <RouterLink v-if="eventLink(crew)" :to="eventLink(crew)">{{ crew.event.name }} <ExternalLink :size="13" /></RouterLink>
              <span class="ui-faint"> · {{ crew.event?.kind === 'championship' ? t('crews.moderation.championship') : t('crews.moderation.race') }}</span>
            </dd>
          </div>
          <div><dt>{{ t('crews.moderation.creator') }}</dt><dd>{{ creatorName(crew) }}</dd></div>
          <div><dt>{{ t('crews.moderation.submitted') }}</dt><dd>{{ when(crew.submitted_at) }}</dd></div>
          <div v-if="crew.ever_approved"><dt>{{ t('crews.moderation.again') }}</dt><dd>{{ t('crews.moderation.againText') }}</dd></div>
          <div v-if="crew.rejection_reason"><dt>{{ t('crews.moderation.reason') }}</dt><dd>{{ crew.rejection_reason }}</dd></div>
        </dl>

        <details v-if="crew.history?.length" class="crew-mod__history">
          <summary>{{ t('crews.moderation.history', { count: crew.history.length }) }}</summary>
          <ol v-flow>
            <li v-for="(entry, index) in crew.history" :key="index"><span class="ui-faint">{{ when(entry.at) }}</span> {{ historyLabel(crew, entry) }}</li>
          </ol>
        </details>

        <div v-if="crew.status === 'pending'" v-flow class="crew-mod__actions">
          <Transition name="ui-swap" v-bind="pinned">
          <form v-if="rejectingId === crew.id" class="crew-mod__reject" @submit.prevent="reject(crew)">
            <label class="crew-mod__reason">
              <span class="ui-label">{{ t('crews.moderation.reasonLabel') }}</span>
              <textarea v-model="reason" class="ui-textarea" rows="3" :maxlength="REASON_MAX" required :aria-invalid="Boolean(visibleReasonError)" :placeholder="t('crews.moderation.reasonPlaceholder')"></textarea>
              <span class="ui-faint crew-mod__hint">{{ visibleReasonError || t('crews.moderation.reasonHint') }}</span>
            </label>
            <div class="crew-mod__buttons">
              <button class="ui-btn ui-btn--danger ui-btn--sm" type="submit" :disabled="busyId === crew.id || Boolean(reasonError)"><X :size="15" />{{ t('crews.moderation.reject') }}</button>
              <button class="ui-btn ui-btn--ghost ui-btn--sm" type="button" @click="rejectingId = null">{{ t('common.cancel') }}</button>
            </div>
          </form>
          <div v-else class="crew-mod__buttons">
            <button class="ui-btn ui-btn--primary ui-btn--sm" type="button" :disabled="busyId === crew.id" @click="approve(crew)"><Check :size="15" />{{ t('crews.moderation.approve') }}</button>
            <button class="ui-btn ui-btn--outline ui-btn--sm" type="button" :disabled="busyId === crew.id" @click="startReject(crew)"><X :size="15" />{{ t('crews.moderation.reject') }}</button>
          </div>
          </Transition>
        </div>
      </CrewCard>
    </TransitionGroup>
    </Transition>
  </div>
</template>

<style scoped>
.crew-mod {
  display: grid;
  gap: 16px;
  max-width: 880px;
}

.crew-mod__lead {
  margin: 0;
}

.crew-mod--embedded {
  max-width: none;
}

.crew-mod__list {
  position: relative;
  display: grid;
  gap: 12px;
}

/* A leaving card is taken out of the flow: keep it at full width while it fades. */
.crew-mod__list > .ui-list-leave-active {
  inset-inline: 0;
}

.crew-mod__list:empty {
  display: none;
}

/* The empty state waits for the last card to fade, so the two do not overlap. */
.crew-mod-empty-enter-active {
  transition: opacity var(--dur-2) var(--ease-out) 200ms;
}

.crew-mod-empty-leave-active {
  transition: opacity 140ms linear;
}

.crew-mod-empty-enter-from,
.crew-mod-empty-leave-to {
  opacity: 0;
}

.crew-mod__facts {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(180px, 1fr));
  gap: 8px 16px;
  margin: 4px 0 0;
}

.crew-mod__facts dt {
  color: var(--c-text-3);
  font-size: 12px;
}

.crew-mod__facts dd {
  margin: 0;
  font-size: 14px;
  overflow-wrap: anywhere;
}

.crew-mod__facts a {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  color: var(--c-accent-text);
}

/* Browsers without ::details-content just open it at once. */
.crew-mod__history {
  interpolate-size: allow-keywords;
}

.crew-mod__history::details-content {
  height: 0;
  overflow: clip;
  transition: height 240ms var(--ease-ios), content-visibility 240ms allow-discrete;
}

.crew-mod__history[open]::details-content {
  height: auto;
}

@media (prefers-reduced-motion: reduce) {
  .crew-mod__history::details-content {
    transition: none;
  }
}

.crew-mod__history summary {
  color: var(--c-text-2);
  cursor: pointer;
  font-size: 13px;
}

.crew-mod__history ol {
  display: grid;
  gap: 4px;
  margin: 8px 0 0;
  padding-left: 20px;
  font-size: 13px;
}

.crew-mod__actions,
.crew-mod__reject,
.crew-mod__reason {
  display: grid;
  gap: 8px;
}

.crew-mod__buttons {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.crew-mod__hint {
  font-size: 12px;
}
</style>
