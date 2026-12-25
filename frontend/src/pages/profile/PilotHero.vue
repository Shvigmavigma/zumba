<script setup>
// Profile hero on a carbon plate, finished in the pilot's overall rank (best
// RER across simulators): the backdrop, rim and avatar ring grow from matte
// rookie to a champion's animated aura, and the rank strip shows the way to
// the next tier. Beside it, the pilot's medals (MedalShelf); the RER of each
// simulator is on the licences further down.
// The season champion (seasonChampion.js) gets a banner of their own instead
// of the rank backdrop: the title is not a rating, so the rank strip stays
// and keeps showing the RER tier next to it. The endurance winners
// (enduranceWinner.js) get theirs the same way.
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { CalendarDays, CircleOff, Crown, MessageCircle, Timer, Users } from 'lucide-vue-next'
import RankAura from '../../ui/rank/RankAura.vue'
import RankEmblem from '../../ui/rank/RankEmblem.vue'
import RankScene from '../../ui/rank/RankScene.vue'
import EnduranceBackdrop from '../../ui/rank/EnduranceBackdrop.vue'
import SeasonChampionBackdrop from '../../ui/rank/SeasonChampionBackdrop.vue'
import PilotRoles from '../../components/PilotRoles.vue'
import IracingStrip from './IracingStrip.vue'
import MedalShelf from './MedalShelf.vue'
import RankStrip from './RankStrip.vue'
import UserAvatar from '../../components/UserAvatar.vue'
import { countryCode } from '../../countries'
import { countryLabel, roleLabel } from '../../i18nLabels'
import { DEFAULT_LICENSE_TIERS, formatPilotNumber, pilotName, ratingRaceCountForGame, teamHref, teamShortName } from '../../pilotDisplay'
import { IRACING_GAME } from '../../iracing'
import { isRerExcluded, overallRank } from '../../ranks'
import { ENDURANCE_FINISH, pilotTitle } from '../../pilotTitle'
import { formatShortDate } from '../../timezone'

const props = defineProps({
  pilot: { type: Object, required: true },
  tiers: { type: Array, default: () => DEFAULT_LICENSE_TIERS },
  own: { type: Boolean, default: false },
  /** The pilot's iRacing licence and iRating: null before the first race, undefined for no strip. */
  iracing: { type: Object, default: undefined },
  iracingPending: { type: Boolean, default: false }
})
defineEmits(['open-avatar'])

const { t } = useI18n()
const name = computed(() => pilotName(props.pilot, props.pilot.login))
const code = computed(() => countryCode(props.pilot.country))
// A pilot outside the rating has no tiers to climb: no strip.
const excluded = computed(() => isRerExcluded(props.pilot))
const rank = computed(() => overallRank(props.pilot, props.tiers))
const title = computed(() => pilotTitle(props.pilot))
const endurance = computed(() => title.value?.finish === ENDURANCE_FINISH)
const titleCopy = computed(() => (endurance.value ? 'profilePage.enduranceTitle' : 'profilePage.seasonTitle'))
</script>

<template>
  <section class="hero ui-carbon" :class="{ 'hero--title ui-dark': title }" :data-rank="rank.key" :data-title="title?.finish">
    <EnduranceBackdrop v-if="endurance" cx="var(--scene-cx)" cy="var(--scene-cy)" />
    <SeasonChampionBackdrop v-else-if="title" cx="var(--scene-cx)" cy="var(--scene-cy)" />
    <template v-else>
      <div class="hero__rank" aria-hidden="true">
        <span class="hero__rank-glow"></span>
        <RankScene :rank="rank.key" :seed="pilot.id || 1" cx="var(--scene-cx)" cy="var(--scene-cy)" />
        <RankEmblem v-if="rank.level >= 1" class="hero__rank-crest" :rank="rank.key" :size="300" />
      </div>
      <RankAura :rank="rank.key" size="lg" :seed="pilot.id || 1" glint />
    </template>
    <div class="hero__identity">
      <button class="hero__avatar" type="button" :aria-label="t('profilePage.actions.openAvatar')" @click="$emit('open-avatar')">
        <UserAvatar class="hero__avatar-img" :src="pilot.avatar_url" :color="pilot.avatar_color" :label="pilot.nickname || pilot.login" />
        <span class="hero__number ui-num">#{{ formatPilotNumber(pilot.pilot_number) }}</span>
      </button>
      <div class="hero__text">
        <p class="ui-eyebrow">
          {{ own ? t('profilePage.ownEyebrow') : t('profilePage.eyebrow') }}
          <template v-if="pilot.role && pilot.role !== 'pilot'"> · {{ roleLabel(t, pilot.role) }}</template>
          <span v-if="pilot.country" class="hero__country">
            <span v-if="code" class="hero__code">{{ code }}</span>{{ countryLabel(t, pilot.country) }}
          </span>
        </p>
        <p v-if="title" class="hero__title">
          <span class="hero__title-pill"><component :is="endurance ? Timer : Crown" :size="14" />{{ t(`${titleCopy}.pill`) }}</span>
          <b class="hero__title-event">{{ title.event }}</b>
          <span class="hero__title-note">{{ t(`${titleCopy}.note`) }}</span>
        </p>
        <h1 v-split class="hero__name ui-display">{{ name }}</h1>
        <p class="hero__nick">
          <span>{{ pilot.nickname || pilot.login }}</span>
          <PilotRoles :roles="pilot.pilot_roles" :limit="4" />
        </p>
        <ul class="hero__links">
          <li>
            <RouterLink v-if="pilot.team_id" class="hero__chip" :to="teamHref(pilot.team_id)" :title="pilot.team_name">
              <Users :size="14" /><b>{{ teamShortName(pilot.team_name, pilot.team_abbreviation) }}</b>{{ pilot.team_name }}
            </RouterLink>
            <span v-else class="hero__chip is-muted"><Users :size="14" />{{ t('profilePage.about.noTeam') }}</span>
          </li>
          <li v-if="pilot.discord"><span class="hero__chip"><MessageCircle :size="14" />{{ pilot.discord }}</span></li>
          <li><span class="hero__since"><CalendarDays :size="14" />{{ t('profilePage.since', { date: formatShortDate(pilot.created_at) }) }}</span></li>
        </ul>
        <p v-if="excluded" class="hero__excluded"><CircleOff :size="15" /><b>{{ t('common.rerExcluded') }}</b>{{ t('profilePage.rerExcludedNote') }}</p>
        <div v-if="!excluded || iracing !== undefined || iracingPending" class="hero__ratings">
          <RankStrip v-if="!excluded" :rank="rank" :tiers="tiers" />
          <IracingStrip v-if="iracing !== undefined" :stats="iracing" />
          <span v-else-if="iracingPending" class="ui-skeleton" :class="{ 'has-line': ratingRaceCountForGame(pilot, IRACING_GAME) > 1 }" aria-hidden="true"></span>
        </div>
        <div v-if="$slots.actions" class="hero__actions"><slot name="actions" /></div>
      </div>
    </div>

    <MedalShelf class="hero__medals" :medals="pilot.medals || []" :own="own" />
  </section>
</template>

<style scoped>
.hero__excluded {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px 8px;
  margin: 0;
  color: var(--c-text-2);
  font-size: 13.5px;
}

.hero__excluded b {
  color: var(--c-text);
}

.hero {
  /* The rank scene radiates from the avatar: padding + ring + half the avatar. */
  --scene-cx: calc(clamp(20px, 3vw, 36px) + 5px + clamp(92px, 10vw, 128px) / 2);
  --scene-cy: 50%;
  position: relative;
  display: grid;
  /* A long row of medals wraps instead of squeezing the name. */
  grid-template-columns: minmax(0, 1fr) fit-content(40%);
  align-items: center;
  gap: 24px 32px;
  padding: clamp(20px, 3vw, 36px);
  overflow: hidden;
  border: 1px solid var(--c-line);
  border-radius: var(--r-xl);
  box-shadow: var(--shadow-1);
}

/* ---------- Rank backdrop ---------- */
.hero__rank {
  position: absolute;
  inset: 0;
  overflow: hidden;
  border-radius: inherit;
  pointer-events: none;
}

.hero__rank > * {
  position: absolute;
}

.hero__rank-glow {
  inset: 0;
  background:
    radial-gradient(40% 70% at 8% 50%, color-mix(in srgb, var(--rank-2) 24%, transparent), transparent 70%),
    radial-gradient(50% 80% at 100% 0%, color-mix(in srgb, var(--bm-blue) 18%, transparent), transparent 70%);
}

.hero__rank-crest {
  top: 50%;
  right: -60px;
  opacity: 0.1;
  transform: translateY(-50%) rotate(-12deg);
}

/* ---------- Title: season champion, endurance winner ---------- */
/* Dark in both themes (.ui-dark); the backdrop draws its own rim. The
   colours come with [data-title] (design/ranks.css). */
.hero--title {
  border-color: transparent;
  background: var(--title-base);
  box-shadow: var(--shadow-2), 0 30px 90px -44px rgba(var(--title-glow), 0.6);
}

.hero--title .hero__avatar {
  background: conic-gradient(from var(--rank-angle), var(--title-ring));
  box-shadow: 0 0 44px rgba(var(--title-glow), 0.45);
  animation: hero-ring 9s linear infinite;
}

.hero__title {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px 12px;
  margin: 0;
}

.hero__title-pill {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  min-height: 28px;
  padding: 0 12px;
  border-radius: var(--r-pill);
  background: var(--title-pill);
  color: var(--title-ink);
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 700;
  letter-spacing: 0.12em;
  text-transform: uppercase;
  box-shadow: 0 8px 24px -10px rgba(var(--title-glow), 0.9);
}

.hero__title-event {
  color: var(--title-2);
  font-family: var(--font-display);
  font-size: 13px;
  font-weight: 800;
  letter-spacing: 0.04em;
  text-transform: uppercase;
}

/* Says what the title is: won on track, not a rating. */
.hero__title-note {
  flex-basis: 100%;
  color: var(--c-text-2);
  font-size: 12.5px;
  line-height: 1.4;
}

.hero__identity {
  position: relative;
  z-index: 3;
  display: flex;
  align-items: center;
  gap: clamp(16px, 2.4vw, 28px);
  min-width: 0;
}

.hero__avatar {
  position: relative;
  flex: 0 0 auto;
  padding: 5px;
  border: 0;
  border-radius: 50%;
  background: conic-gradient(from var(--rank-angle), var(--rank-1), var(--rank-2), var(--rank-3), var(--rank-2), var(--rank-1));
  cursor: zoom-in;
  box-shadow: 0 0 40px var(--rank-glow);
  transition: transform var(--dur-3) var(--ease-ios);
}

/* From gold upwards the ring turns, faster at the top. */
.hero[data-rank='gold'] .hero__avatar,
.hero[data-rank='platinum'] .hero__avatar {
  animation: hero-ring 9s linear infinite;
}

.hero[data-rank='diamond'] .hero__avatar,
.hero[data-rank='champ'] .hero__avatar {
  animation: hero-ring 5s linear infinite;
}

@keyframes hero-ring {
  to {
    --rank-angle: 360deg;
  }
}

.hero__avatar:hover {
  transform: scale(1.03) rotate(-2deg);
}

.hero__avatar-img {
  width: clamp(92px, 10vw, 128px);
  height: clamp(92px, 10vw, 128px);
  border: 3px solid var(--c-bg);
  box-shadow: none;
}

.hero__number {
  position: absolute;
  right: -6px;
  bottom: 2px;
  padding: 4px 8px;
  border-radius: 9px;
  background: #fff;
  color: #05070d;
  font-size: 13px;
  font-weight: 700;
  box-shadow: 0 6px 16px rgba(0, 0, 0, 0.35);
}

.hero__text {
  display: grid;
  flex: 1 1 auto;
  gap: 8px;
  min-width: 0;
}

.hero__country {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  margin-left: 6px;
}

.hero__code {
  padding: 1px 5px;
  border: 1px solid var(--c-line-strong);
  border-radius: 4px;
  color: var(--c-text);
  font-size: 10px;
}

.hero__name {
  color: var(--c-text);
  font-size: clamp(28px, 4.2vw, 54px);
  overflow-wrap: anywhere;
}

.hero__nick {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin: 0;
  color: var(--c-text-2);
  font-size: 15px;
}

.hero__links {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 12px;
  margin: 4px 0 0;
  padding: 0;
  list-style: none;
}

.hero__chip {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  min-height: 32px;
  max-width: 320px;
  padding: 0 12px;
  overflow: hidden;
  border: 1px solid var(--c-line-strong);
  border-radius: var(--r-pill);
  background: var(--c-sunken);
  color: var(--c-text);
  font-size: 13px;
  text-decoration: none;
  text-overflow: ellipsis;
  white-space: nowrap;
  transition: border-color var(--dur-2);
}

a.hero__chip:hover {
  border-color: var(--c-blue-line);
}

.hero__chip b {
  font-family: var(--font-mono);
  font-size: 11px;
  letter-spacing: 0.06em;
}

.hero__chip.is-muted {
  color: var(--c-text-3);
}

.hero__since {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  color: var(--c-text-3);
  font-size: 13px;
}

/* Side by side while both fit; next to a row of medals or on a phone one under the other. */
.hero__ratings {
  display: flex;
  flex-wrap: wrap;
  gap: 10px 12px;
  margin-top: 4px;
}

.hero__ratings > * {
  flex: 1 1 390px;
  box-sizing: border-box;
  min-width: 0;
  max-width: 520px;
  min-height: 96px;
}

.hero__ratings > .ui-skeleton {
  border-radius: var(--r-lg);
}

.hero__medals {
  position: relative;
  z-index: 3;
  justify-self: end;
}

.hero__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 6px;
}

@media (prefers-reduced-motion: reduce) {
  .hero__avatar {
    animation: none !important;
  }
}

@media (max-width: 1100px) {
  .hero {
    --scene-cy: clamp(140px, 22vw, 190px);
    grid-template-columns: minmax(0, 1fr);
  }

  .hero__medals {
    justify-self: start;
  }
}

@media (max-width: 600px) {
  .hero {
    --scene-cy: calc(clamp(20px, 3vw, 36px) + 5px + clamp(92px, 10vw, 128px) / 2);
  }

  .hero__identity {
    flex-direction: column;
    align-items: stretch;
  }

  .hero__avatar {
    align-self: flex-start;
  }

  .hero__ratings > * {
    flex-basis: 100%;
  }

  /* IracingStrip puts its line on a row of its own here. */
  .hero__ratings > .has-line {
    min-height: 146px;
  }
}
</style>
