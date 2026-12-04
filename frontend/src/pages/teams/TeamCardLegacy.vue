<script setup>
// A LEGACY team's card: a team that stood at the origins of BMRL gets its
// own edition of the garage card. The livery takes the whole card: the team
// colour washing down from the top into near-black, slanted bands and fine
// slanted pinstripes, and the tag set huge as an outlined monogram behind
// the team. The team stands centred over it (crest, tag with LEGACY after
// it, name, owner, motto), and its average RER is the card's headline, set
// like a figure card: a thin wide label, a big number that counts up, a thin
// caption with the roster. Always dark, whatever the theme: it is a livery,
// not a surface. The same size as the other cards, so a row stays even.
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { ArrowUpRight, Bell, Crown } from 'lucide-vue-next'
import TeamAvatar from '../../components/TeamAvatar.vue'
import CountUp from '../../ui/fx/CountUp.vue'
import HoverNote from '../../ui/HoverNote.vue'
import { formatRating, teamShortName } from '../../pilotDisplay'
import SeatMeter from './SeatMeter.vue'
import { isTeamFull, teamStyle } from './teamUtils'

const props = defineProps({
  team: { type: Object, required: true },
  busy: { type: Boolean, default: false },
  preview: { type: Boolean, default: false }
})
const emit = defineEmits(['open'])
const { t } = useI18n()

const abbreviation = computed(() => teamShortName(props.team.name, props.team.abbreviation))
const full = computed(() => isTeamFull(props.team))
const owner = computed(() => props.team.owner_nickname || props.team.owner_login || t('teams.noOwner'))
const pendingTitle = computed(() => t('teams.pendingApplicationsNotice', { count: props.team.pending_application_count || 0 }))
const showApplication = computed(() => props.team.my_application_status === 'pending' && !props.team.is_member)
</script>

<template>
  <div v-tilt="5" class="lcard-tilt" :class="{ 'is-preview': preview }">
    <article
      class="lcard"
      :class="{ 'is-mine': team.is_member, 'is-busy': busy, 'is-preview': preview }"
      :style="teamStyle(team.avatar_color)"
      :aria-busy="busy || null"
    >
      <div class="lcard__art" aria-hidden="true">
        <span class="lcard__wash"></span>
        <span class="lcard__bands"></span>
        <span class="lcard__pins"></span>
        <span class="lcard__mono ui-outline-text">{{ abbreviation }}</span>
        <span class="lcard__grain"></span>
        <span class="lcard__stripe"></span>
        <span v-if="busy" class="lcard__progress"></span>
      </div>

      <div class="lcard__top">
        <div class="lcard__flags">
          <span v-if="team.pending_application_count > 0" class="ui-chip ui-chip--red" :title="pendingTitle" :aria-label="pendingTitle">
            <Bell :size="12" />{{ team.pending_application_count }}
          </span>
          <span v-if="team.is_owner" class="ui-chip ui-chip--blue">{{ t('teamsPage.card.owner') }}</span>
          <span v-else-if="team.is_member" class="ui-chip ui-chip--green">{{ t('teamsPage.card.mine') }}</span>
          <span v-else-if="showApplication" class="ui-chip ui-chip--amber">{{ t('teams.applicationStatuses.pending') }}</span>
          <span v-if="full && !preview" class="ui-chip lcard__chip">{{ t('teamsPage.card.full') }}</span>
        </div>
        <span v-if="!preview" class="lcard__go" aria-hidden="true"><ArrowUpRight :size="16" /></span>
      </div>

      <div class="lcard__who">
        <TeamAvatar class="lcard__avatar" :src="team.avatar_url" :color="team.avatar_color" :label="team.name || t('teams.newTeam')" />
        <div class="lcard__tags">
          <span class="lcard__code">{{ abbreviation }}</span>
          <HoverNote class="lcard__legacy" :title="t('teamsPage.legacy.label')" :text="t('teamsPage.legacy.note')" tabindex="0">
            {{ t('teamsPage.legacy.label') }}<span class="ui-sr">. {{ t('teamsPage.legacy.note') }}</span>
          </HoverNote>
        </div>
        <h3 class="lcard__name">{{ team.name || t('teams.newTeam') }}</h3>
        <p class="lcard__owner"><Crown :size="12" />{{ owner }}</p>
        <p class="lcard__desc">{{ team.description || t('teams.noDescription') }}</p>
      </div>

      <div class="lcard__figure">
        <p class="lcard__label">{{ t('teamsPage.card.rating') }}</p>
        <p class="lcard__value"><CountUp :value="formatRating(team.average_rating)" /></p>
        <p class="lcard__caption">{{ t('teamsPage.legacy.roster', { count: team.member_count, limit: team.member_limit }) }}</p>
        <SeatMeter class="lcard__meter" :count="team.member_count" :limit="team.member_limit" :label="t('teams.membersCount', { count: team.member_count, limit: team.member_limit })" />
      </div>

      <button
        v-if="!preview"
        class="lcard__hit"
        type="button"
        :disabled="busy"
        :aria-label="t('teamsPage.card.open', { name: team.name })"
        @click="emit('open', team)"
      ></button>
    </article>
    <span class="ui-glare" aria-hidden="true"></span>
  </div>
</template>

<style scoped>
.lcard-tilt {
  position: relative;
  height: 100%;
  border-radius: var(--r-xl);
}

/* The card is a dark livery in any theme, so its text colours are its own. */
.lcard {
  --ink: #f4f6fa;
  --ink-2: rgba(244, 246, 250, 0.72);
  --ink-3: rgba(244, 246, 250, 0.5);
  --base: #07090d;
  --team-vis: color-mix(in srgb, var(--team) 74%, var(--ink) 26%);
  position: relative;
  display: flex;
  flex-direction: column;
  height: 100%;
  padding: 14px 18px 22px;
  border: 1px solid color-mix(in srgb, var(--team) 42%, #1c2230);
  border-radius: var(--r-xl);
  background: var(--base);
  box-shadow: var(--shadow-1);
  color: var(--ink);
  container-type: inline-size;
  isolation: isolate;
  transition:
    transform var(--dur-3) var(--ease-ios),
    box-shadow var(--dur-3) var(--ease-out),
    border-color var(--dur-3) var(--ease-out);
}

.lcard:not(.is-preview):hover {
  border-color: color-mix(in srgb, var(--team) 65%, #1c2230);
  box-shadow:
    var(--shadow-1),
    0 22px 48px -18px color-mix(in srgb, var(--team) 55%, transparent);
  transform: translateY(-4px);
}

.lcard.is-mine {
  border-color: color-mix(in srgb, var(--bm-green) 55%, #1c2230);
}

/* ---------- The livery ---------- */
.lcard__art {
  position: absolute;
  inset: 0;
  z-index: 0;
  overflow: hidden;
  border-radius: inherit;
  isolation: isolate;
}

.lcard__art > span {
  position: absolute;
  pointer-events: none;
}

/* The team colour, strongest in the top right corner, washing down into the
   card's near-black by the middle. */
.lcard__wash {
  inset: 0;
  background:
    radial-gradient(120% 62% at 94% -10%, color-mix(in srgb, var(--team) 58%, transparent), transparent 60%),
    linear-gradient(180deg, color-mix(in srgb, var(--team) 22%, var(--base)) 0%, var(--base) 55%);
}

/* Two slanted bands, the team's and a lighter one, across the top right;
   they are gone before the name. */
.lcard__bands {
  inset: 0 -40px 54% -20px;
  background: linear-gradient(
    116deg,
    transparent 0 52%,
    var(--team) 52% 63%,
    transparent 63% 66%,
    color-mix(in srgb, var(--team) 55%, #fff 45%) 66% 69%,
    transparent 69%
  );
  opacity: 0.92;
  -webkit-mask-image: linear-gradient(180deg, #000 25%, transparent 100%);
  mask-image: linear-gradient(180deg, #000 25%, transparent 100%);
  transition: transform 900ms var(--ease-ios);
}

/* Fine slanted pinstripes across the top half. */
.lcard__pins {
  inset: 0 0 45% 0;
  background: repeating-linear-gradient(116deg, transparent 0 12px, rgba(255, 255, 255, 0.055) 12px 13px);
  -webkit-mask-image: linear-gradient(180deg, #000 20%, transparent 100%);
  mask-image: linear-gradient(180deg, #000 20%, transparent 100%);
}

/* The tag as a monogram, as wide as the card, behind the crest. */
.lcard__mono {
  top: 8px;
  left: 50%;
  --outline-color: color-mix(in srgb, var(--team) 45%, #fff 55%);
  --outline-width: 1.2px;
  font-family: var(--font-display);
  font-size: 34cqw;
  font-weight: 800;
  letter-spacing: 0.02em;
  line-height: 1;
  white-space: nowrap;
  opacity: 0.6;
  transform: translateX(-50%);
  -webkit-mask-image: linear-gradient(180deg, #000 35%, transparent 95%);
  mask-image: linear-gradient(180deg, #000 35%, transparent 95%);
  transition: letter-spacing 900ms var(--ease-ios);
}

/* A little film grain, so the livery reads as a print, not a gradient. */
.lcard__grain {
  inset: 0;
  background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='140' height='140'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='.85' numOctaves='3' stitchTiles='stitch'/%3E%3CfeColorMatrix values='0 0 0 0 1 0 0 0 0 1 0 0 0 0 1 0 0 0 .6 0'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E");
  mix-blend-mode: overlay;
  opacity: 0.18;
}

/* A livery stripe along the bottom edge, in the team colour. */
.lcard__stripe {
  inset: auto 0 0;
  height: 3px;
  background: var(--team);
  opacity: 0.9;
}

.lcard__progress {
  inset: auto 0 0;
  height: 2px;
  background: linear-gradient(90deg, transparent, var(--bm-cyan), transparent);
  animation: lcard-progress 1s linear infinite;
}

.lcard:not(.is-preview):hover .lcard__bands {
  transform: translateX(-30px);
}

.lcard:not(.is-preview):hover .lcard__mono {
  letter-spacing: 0.08em;
}

/* ---------- Corners: status chips, the way in (level with the crest) ---------- */
.lcard__top {
  position: absolute;
  top: 14px;
  right: 14px;
  left: 14px;
  z-index: 1;
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 8px;
  pointer-events: none;
}

/* Chips wrap rather than reach the crest in the middle. */
.lcard__flags {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  max-width: calc(50% - 40px);
}

.lcard__flags .ui-chip {
  -webkit-backdrop-filter: blur(10px);
  backdrop-filter: blur(10px);
}

.lcard__chip {
  --chip-bg: rgba(7, 9, 13, 0.6);
  color: var(--ink-2);
}

.lcard__go {
  display: grid;
  flex: none;
  place-items: center;
  width: 30px;
  height: 30px;
  margin-left: auto;
  border: 1px solid rgba(244, 246, 250, 0.22);
  border-radius: 50%;
  background: rgba(7, 9, 13, 0.35);
  color: var(--ink-2);
  transition:
    transform var(--dur-3) var(--ease-spring),
    background-color var(--dur-2),
    color var(--dur-2),
    border-color var(--dur-2);
}

.lcard:hover .lcard__go {
  border-color: transparent;
  background: var(--bm-blue);
  color: #fff;
  transform: rotate(45deg);
}

/* ---------- The team, centred ---------- */
/* No z-index of its own: the LEGACY mark inside has to rise above the hit
   area, which a stacking context here would keep it under. */
.lcard__who {
  position: relative;
  display: grid;
  justify-items: center;
  gap: 5px;
  min-width: 0;
  text-align: center;
}

.lcard :deep(.lcard__avatar.team-avatar) {
  width: 56px;
  height: 56px;
  border: 2px solid color-mix(in srgb, var(--team-vis) 70%, #1c2230);
  border-radius: 17px;
  box-shadow: 0 0 0 4px var(--base), 0 14px 26px -10px rgba(0, 0, 0, 0.7);
  transition: transform var(--dur-3) var(--ease-spring);
}

.lcard:not(.is-preview):hover :deep(.lcard__avatar.team-avatar) {
  transform: translateY(-3px) rotate(-3deg);
}

.lcard__tags {
  display: flex;
  flex-wrap: wrap;
  justify-content: center;
  gap: 6px;
  margin-top: 6px;
}

.lcard__code {
  padding: 4px 9px;
  border-radius: 8px;
  background: var(--team);
  color: var(--team-ink);
  font-family: var(--font-display);
  font-size: 12px;
  font-weight: 800;
  letter-spacing: 0.12em;
  line-height: 1.1;
}

/* What the team is to the league, with its note. Above the card's hit area,
   so the pointer reaches it. */
.lcard__legacy {
  position: relative;
  z-index: 3;
  display: inline-flex;
  align-items: center;
  padding: 3px 8px;
  border: 1px solid color-mix(in srgb, var(--team-vis) 70%, transparent);
  border-radius: 8px;
  background: color-mix(in srgb, var(--team) 18%, rgba(7, 9, 13, 0.55));
  color: color-mix(in srgb, var(--team) 25%, var(--ink));
  font-family: var(--font-display);
  font-size: 10.5px;
  font-weight: 800;
  letter-spacing: 0.16em;
  line-height: 1.1;
  cursor: help;
  outline: none;
}

.lcard__legacy:focus-visible {
  outline: 2px solid var(--bm-blue-bright);
  outline-offset: 2px;
}

.lcard__name {
  max-width: 100%;
  margin: 4px 0 0;
  overflow: hidden;
  color: var(--ink);
  font-family: var(--font-display);
  font-size: 16px;
  font-weight: 700;
  letter-spacing: 0;
  line-height: 1.2;
  text-overflow: ellipsis;
  text-transform: uppercase;
  white-space: nowrap;
}

.lcard__owner {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  max-width: 100%;
  margin: 0;
  overflow: hidden;
  color: var(--ink-2);
  font-size: 13px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.lcard__owner svg {
  flex: 0 0 auto;
  color: var(--bm-gold);
}

.lcard__desc {
  max-width: 100%;
  margin: 0;
  overflow: hidden;
  color: var(--ink-3);
  font-size: 12.5px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

/* ---------- The headline figure ---------- */
.lcard__figure {
  position: relative;
  z-index: 1;
  display: grid;
  justify-items: center;
  gap: 5px;
  margin-top: auto;
  padding-top: 16px;
  text-align: center;
}

.lcard__figure::before {
  position: absolute;
  inset: 0 12% auto;
  height: 1px;
  background: linear-gradient(90deg, transparent, rgba(244, 246, 250, 0.16), transparent);
  content: '';
}

.lcard__label,
.lcard__caption {
  margin: 0;
  color: var(--ink-3);
  font-family: var(--font-display);
  font-size: 10px;
  font-weight: 300;
  letter-spacing: 0.22em;
  line-height: 1.2;
  text-transform: uppercase;
}

.lcard__caption {
  letter-spacing: 0.12em;
}

.lcard__value {
  margin: 2px 0 0;
  color: #fff;
  font-family: var(--font-display);
  font-size: 44px;
  font-weight: 500;
  font-variant-numeric: tabular-nums;
  letter-spacing: -0.01em;
  line-height: 1;
}

.lcard__meter {
  width: min(180px, 72%);
  margin-top: 6px;
}

/* ---------- Hit area ---------- */
.lcard__hit {
  position: absolute;
  inset: 0;
  z-index: 2;
  width: 100%;
  padding: 0;
  border: 0;
  border-radius: inherit;
  background: transparent;
  cursor: pointer;
  -webkit-tap-highlight-color: transparent;
}

.lcard__hit:disabled {
  cursor: progress;
}

.lcard__hit:focus-visible {
  outline: 2px solid var(--bm-blue-bright);
  outline-offset: 3px;
}

.lcard:not(.is-preview):active {
  transform: translateY(-2px) scale(0.985);
}

@keyframes lcard-progress {
  from {
    transform: translateX(-100%);
  }
  to {
    transform: translateX(100%);
  }
}

@media (prefers-reduced-motion: reduce) {
  .lcard,
  .lcard__bands,
  .lcard__mono,
  .lcard__go {
    transition: none;
  }

  .lcard__progress {
    animation: none;
  }
}
</style>
