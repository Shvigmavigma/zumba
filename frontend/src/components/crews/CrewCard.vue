<script setup>
// One crew: its door number, name (with the system number for equal names),
// car, moderation status and pilots. The status of each pilot is shown to the
// crew itself and to staff; others see the pilots who joined. The actions of
// whoever looks at it come in through the default slot.
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { Car, Crown, Paintbrush, UserMinus } from 'lucide-vue-next'
import UserAvatar from '../UserAvatar.vue'
import { carWithClass } from '../../carClasses'
import { formatPilotNumber } from '../../pilotDisplay'
import { crewPilotName } from '../../crews'

const props = defineProps({
  crew: { type: Object, required: true },
  maxPilots: { type: Number, default: 0 },
  /** Classes of a multiclass event with their cars, [{ name, cars }]. */
  carClasses: { type: Array, default: () => [] },
  showStatus: { type: Boolean, default: false },
  removable: { type: Boolean, default: false },
  busy: { type: Boolean, default: false },
  mine: { type: Boolean, default: false }
})
const emit = defineEmits(['remove'])
const { t } = useI18n()

const STATUS_TONES = { pending: 'amber', approved: 'green', rejected: 'red' }
const MEMBER_TONES = { accepted: 'green', invited: 'blue', queued: 'amber', declined: 'red' }

const seats = computed(() => props.crew.members.filter((member) => ['accepted', 'invited', 'queued'].includes(member.status)).length)
const members = computed(() => props.crew.members.filter((member) => member.status !== 'canceled'))
</script>

<template>
  <article class="crew" :class="{ 'is-mine': mine }">
    <span class="crew__plate ui-num" aria-hidden="true">{{ crew.race_number ? formatPilotNumber(crew.race_number) : '—' }}</span>
    <div v-flow class="crew__main">
      <div v-flow class="crew__head">
        <strong class="crew__name">{{ crew.display_name }}</strong>
        <span v-if="showStatus" class="ui-chip" :class="`ui-chip--${STATUS_TONES[crew.status]}`">{{ t(`crews.status.${crew.status}`) }}</span>
        <span v-if="maxPilots" class="ui-faint ui-num crew__seats" :title="t('crews.card.seatsTitle')">{{ t('crews.card.seats', { used: seats, max: maxPilots }) }}</span>
      </div>
      <span v-if="crew.car_model" class="crew__car"><Car :size="14" />{{ carWithClass(carClasses, crew.car_model) }}</span>
      <span v-if="mine && crew.livery" class="crew__car crew__livery" :title="t('liveryField.label')"><Paintbrush :size="14" />{{ crew.livery }}</span>
      <TransitionGroup tag="ul" name="ui-list" class="crew__members">
        <li v-for="member in members" :key="member.id" class="crew__member">
          <UserAvatar mini :src="member.user?.avatar_url" :color="member.user?.avatar_color" :label="crewPilotName(member.user, `#${member.user_id}`)" />
          <RouterLink class="crew__pilot" :to="`/pilots/${member.user_id}`">{{ crewPilotName(member.user, `#${member.user_id}`) }}</RouterLink>
          <Crown v-if="member.is_creator" :size="14" class="crew__creator" :aria-label="t('crews.card.creator')" />
          <span v-if="showStatus && !member.is_creator" class="ui-chip crew__member-status" :class="`ui-chip--${MEMBER_TONES[member.status] || 'blue'}`">{{ t(`crews.member.${member.status}`) }}</span>
          <button
            v-if="removable && !member.is_creator"
            class="ui-btn ui-btn--ghost ui-btn--icon ui-btn--sm"
            type="button"
            :disabled="busy"
            :aria-label="t('crews.card.remove', { name: crewPilotName(member.user) })"
            :title="t('crews.card.remove', { name: crewPilotName(member.user) })"
            @click="emit('remove', member)"
          >
            <UserMinus :size="16" />
          </button>
        </li>
      </TransitionGroup>
      <slot />
    </div>
  </article>
</template>

<style scoped>
.crew {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr);
  gap: 16px;
  padding: 16px;
  border: 1px solid var(--c-line);
  border-radius: var(--r-lg);
  background: var(--c-surface);
}

.crew.is-mine {
  border-color: var(--c-blue-line);
  background: var(--c-blue-soft);
}

/* The door number, as on the race registration ticket. */
.crew__plate {
  display: grid;
  place-items: center;
  min-width: 64px;
  height: 44px;
  padding: 0 12px;
  border: 2px solid #0a0f1a;
  border-radius: 10px;
  background: linear-gradient(180deg, #fff, #e8edf6);
  color: #070c18;
  font-size: 20px;
  font-weight: 800;
}

.crew__main {
  display: grid;
  gap: 8px;
  min-width: 0;
}

.crew__head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

.crew__name {
  overflow-wrap: anywhere;
  font-size: 16px;
}

.crew__seats {
  margin-left: auto;
  font-size: 12px;
}

.crew__car {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  color: var(--c-text-2);
  font-size: 13px;
}

.crew__livery {
  white-space: pre-wrap;
  overflow-wrap: anywhere;
}

.crew__livery svg {
  flex: none;
}

.crew__members {
  position: relative;
  display: grid;
  gap: 4px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.crew__member {
  display: flex;
  align-items: center;
  gap: 8px;
  min-height: 32px;
  font-size: 14px;
}

.crew__pilot {
  overflow: hidden;
  color: var(--c-text);
  font-weight: 600;
  text-decoration: none;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.crew__pilot:hover {
  color: var(--c-accent-text);
}

.crew__creator {
  flex: 0 0 auto;
  color: var(--bm-gold);
}

.crew__member-status {
  margin-left: auto;
}

.crew__member-status + .ui-btn,
.crew__creator + .ui-btn {
  margin-left: 4px;
}

@media (max-width: 520px) {
  .crew {
    grid-template-columns: minmax(0, 1fr);
  }

  .crew__plate {
    justify-self: start;
  }
}

.crew__members > .ui-list-leave-active {
  inset-inline: 0;
}
</style>
