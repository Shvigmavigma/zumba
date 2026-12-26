<script setup>
// Which card a pilot with a title is shown in where the simulators come
// together: one of their titles or their current RER rank. (A page about one
// simulator shows the title won in it, see pilotTitle.js.) Each option is drawn with the finish the
// lists use, so it looks the way others will see it. Renders nothing for a
// pilot without titles: there is nothing to choose.
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { Check } from 'lucide-vue-next'
import UserAvatar from './UserAvatar.vue'
import RankAura from '../ui/rank/RankAura.vue'
import { formatPilotNumber, pilotName } from '../pilotDisplay'
import { ENDURANCE_FINISH, cardLooks, isTitleFinish } from '../pilotTitle'
import { overallRank } from '../ranks'
import { useRanks } from '../useRanks'

const props = defineProps({
  pilot: { type: Object, required: true },
  disabled: { type: Boolean, default: false }
})
/** The stored look (pilotTitle.js); null while the pilot has not chosen. */
const model = defineModel({ type: String, default: null })

const { t } = useI18n()
const { tiers } = useRanks()
const rank = computed(() => overallRank(props.pilot, tiers.value))
const name = computed(() => pilotName(props.pilot, props.pilot.login))
const options = computed(() => cardLooks(props.pilot).map((item) => ({
  ...item,
  key: item.finish || rank.value.key,
  label: item.finish ? t(item.finish === ENDURANCE_FINISH ? 'profilePage.enduranceTitle.pill' : 'profilePage.seasonTitle.pill') : t('profileEdit.look.rank'),
  detail: item.event ? `${item.event} · ${item.game}` : t('profileEdit.look.rankNow', { name: rank.value.tier.name })
})))
const selected = computed(() => model.value || options.value[0]?.look)
</script>

<template>
  <div v-if="options.length" v-flow class="looks" role="radiogroup" :aria-label="t('profileEdit.sections.look')">
    <label v-for="(option, index) in options" :key="option.look" class="look" :class="{ 'is-on': selected === option.look, 'is-disabled': disabled }">
      <input class="look__input" type="radio" name="card-look" :value="option.look" :checked="selected === option.look" :disabled="disabled" @change="model = option.look" />
      <span class="look__card rank-surface" :class="{ 'ui-dark': isTitleFinish(option.key) }" :data-rank="option.key" aria-hidden="true">
        <RankAura :rank="option.key" :seed="index + 1" />
        <UserAvatar mini class="look__avatar rank-avatar" :data-rank="option.key" :src="pilot.avatar_url || ''" :color="pilot.avatar_color" :label="name" />
        <span class="look__who">
          <strong class="rank-name" :data-rank="option.key">{{ name }}</strong>
          <small class="ui-num">#{{ formatPilotNumber(pilot.pilot_number) }}</small>
        </span>
      </span>
      <span class="look__caption">
        <span class="look__mark" aria-hidden="true"><Check v-if="selected === option.look" :size="13" :stroke-width="3" /></span>
        <span class="look__text"><b>{{ option.label }}</b><small>{{ option.detail }}</small></span>
      </span>
    </label>
  </div>
</template>

<style scoped>
.looks {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(min(100%, 220px), 1fr));
  gap: 12px;
}

.look {
  position: relative;
  display: grid;
  gap: 10px;
  min-width: 0;
  padding: 10px;
  border: 1px solid var(--c-line);
  border-radius: var(--r-lg);
  background: var(--c-sunken);
  cursor: pointer;
  transition: border-color var(--dur-2), box-shadow var(--dur-2);
}

.look:hover:not(.is-disabled) {
  border-color: var(--c-line-strong);
}

.look.is-on {
  border-color: var(--bm-blue);
  box-shadow: 0 0 0 1px var(--bm-blue);
}

.look:has(.look__input:focus-visible) {
  outline: 2px solid var(--bm-cyan);
  outline-offset: 2px;
}

.look.is-disabled {
  cursor: not-allowed;
  opacity: 0.5;
}

.look__input {
  position: absolute;
  width: 1px;
  height: 1px;
  opacity: 0;
}

.look__card {
  position: relative;
  isolation: isolate;
  display: flex;
  align-items: center;
  gap: 12px;
  min-height: 76px;
  padding: 12px 14px;
  overflow: hidden;
  border: 1px solid var(--c-line);
  border-radius: var(--r-md);
  background-color: var(--c-surface-solid);
}

.look__avatar {
  flex: none;
  width: 42px;
  height: 42px;
}

.look__who {
  position: relative;
  z-index: 3;
  display: grid;
  gap: 2px;
  min-width: 0;
}

.look__who strong {
  overflow: hidden;
  color: var(--c-text);
  font-size: 14.5px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.look__who small {
  color: var(--c-text-2);
  font-size: 12px;
}

.look__caption {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}

.look__mark {
  display: grid;
  flex: none;
  place-items: center;
  width: 20px;
  height: 20px;
  border: 1.5px solid var(--c-line-strong);
  border-radius: 50%;
  color: #fff;
}

.look.is-on .look__mark {
  border-color: var(--bm-blue);
  background: var(--bm-blue);
}

.look__text {
  display: grid;
  gap: 1px;
  min-width: 0;
}

.look__text b {
  color: var(--c-text);
  font-size: 13.5px;
  font-weight: 600;
}

.look__text small {
  color: var(--c-text-3);
  font-size: 12px;
}
</style>
