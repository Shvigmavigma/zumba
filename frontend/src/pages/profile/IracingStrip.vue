<script setup>
// iRacing's own licence and iRating in the profile hero, next to the league's
// rank (RankStrip): read from the results file of the pilot's last league race.
import { computed, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { iratingHistory, iratingLine } from '../../iracing'
import { formatShortDate } from '../../timezone'

const props = defineProps({
  /** `iracing` of GET /users/{id}/analytics; null before the first race. */
  stats: { type: Object, default: null }
})

const { t, n } = useI18n()
const line = computed(() => iratingLine(iratingHistory(props.stats)))
const active = ref(null)
// iRacing's Pro and Pro/WC both come as P, a letter pilots do not know.
const licence = computed(() => (props.stats?.license_class === 'P' ? 'PRO' : props.stats?.license_class))
const licenceLabel = computed(() => t('iracing.stats.licence', { value: `${licence.value} ${props.stats.safety_rating.toFixed(2)}` }))
const change = computed(() => line.value.at(-1)?.change)

function signed(value) {
  return `${value > 0 ? '+' : ''}${n(value)}`
}

function pointLabel(point) {
  return `${point.race_name}, ${formatShortDate(point.recorded_at)}: ${n(point.irating)}${point.change === null ? '' : ` (${signed(point.change)})`}`
}
</script>

<template>
  <div class="irstrip">
    <span v-if="stats?.license_class" class="irstrip__licence" :data-class="stats.license_class" role="img" :aria-label="licenceLabel" :title="licenceLabel">
      <b>{{ licence }}</b>
      <span class="ui-num">{{ stats.safety_rating.toFixed(2) }}</span>
    </span>
    <div class="irstrip__main">
      <div class="irstrip__head">
        <span class="irstrip__logo" role="img" aria-label="iRacing"></span>
        <span v-if="stats?.license_category" class="ui-eyebrow">{{ stats.license_category }}</span>
      </div>
      <p v-if="stats && stats.irating !== null" class="irstrip__value">
        <b class="ui-num">{{ n(stats.irating) }}</b> iRating
        <span v-if="change" class="irstrip__change ui-num" :class="change > 0 ? 'is-up' : 'is-down'" :title="t('iracing.stats.since')">{{ signed(change) }}</span>
      </p>
      <p class="irstrip__note">{{ stats ? t('iracing.stats.asOf', { date: formatShortDate(stats.recorded_at) }) : t('iracing.stats.empty') }}</p>
    </div>
    <div v-if="line.length" class="irstrip__chart" role="group" :aria-label="t('iracing.stats.chart', { from: n(line[0].irating), to: n(line.at(-1).irating) })">
      <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true"><polyline :points="line.map((point) => `${point.x},${point.y}`).join(' ')" /></svg>
      <button
        v-for="point in line"
        :key="point.race_id"
        class="irstrip__race"
        type="button"
        :style="{ left: `${point.x}%`, width: `min(36px, ${100 / (line.length - 1)}%)` }"
        :aria-label="pointLabel(point)"
        @mouseenter="active = point"
        @mouseleave="active = null"
        @focus="active = point"
        @blur="active = null"
      ><i :style="{ top: `${point.y}%` }"></i></button>
      <!-- Shifted by its point's own share, so it never leaves the hero, which clips. -->
      <Transition name="ui-pop">
        <div v-if="active" class="irstrip__tip" :style="{ left: `${active.x}%`, bottom: `${100 - active.y}%`, '--shift': `${-active.x}%` }" aria-hidden="true">
          <strong class="ui-num">{{ n(active.irating) }}<em v-if="active.change" :class="active.change > 0 ? 'is-up' : 'is-down'">{{ signed(active.change) }}</em></strong>
          <span>{{ active.race_name }}</span>
          <small>{{ formatShortDate(active.recorded_at) }}</small>
        </div>
      </Transition>
    </div>
  </div>
</template>

<style scoped>
.irstrip {
  /* iRacing's brand blue and red, from its logo guidelines. */
  --ir-blue: #254185;
  --ir-red: #ce3a2b;
  --ir-wash: 38%;
  position: relative;
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 12px 18px 12px 12px;
  border: 1px solid color-mix(in srgb, var(--ir-blue) 75%, var(--c-line-strong));
  border-radius: var(--r-lg);
  background:
    linear-gradient(100deg, color-mix(in srgb, var(--ir-red) 16%, transparent), transparent 34%),
    linear-gradient(280deg, color-mix(in srgb, var(--ir-blue) var(--ir-wash), transparent), transparent 75%),
    color-mix(in srgb, var(--c-surface-solid) 60%, transparent);
  -webkit-backdrop-filter: blur(12px);
  backdrop-filter: blur(12px);
  animation: irstrip-in var(--dur-3) var(--ease-out);
}

:root[data-theme='light'] .irstrip:not(.ui-dark *) {
  --ir-wash: 16%;
}

/* The tip of a race lies over the medals and buttons next to the strip. */
.irstrip:hover,
.irstrip:focus-within {
  z-index: 4;
}

@keyframes irstrip-in {
  from { opacity: 0; }
}

/* iRacing's own licence colours, so a pilot knows the class at a glance. */
.irstrip__licence {
  --licence: #1450d8;
  --licence-ink: #fff;
  display: grid;
  flex: 0 0 auto;
  place-content: center;
  justify-items: center;
  gap: 3px;
  width: 52px;
  height: 56px;
  border: 1px solid var(--c-line-strong);
  border-radius: var(--r-sm);
  background: var(--licence);
  color: var(--licence-ink);
  font-size: 12px;
  font-weight: 700;
  line-height: 1;
}

.irstrip__licence b {
  font-family: var(--font-display);
  font-size: 22px;
}

.irstrip__licence[data-class='R'] { --licence: #c4171f; }
.irstrip__licence[data-class='D'] { --licence: #ff8a1f; --licence-ink: #1b0d00; }
.irstrip__licence[data-class='C'] { --licence: #ffd21f; --licence-ink: #1b1500; }
.irstrip__licence[data-class='B'] { --licence: #0c7d3a; }
.irstrip__licence[data-class='P'] { --licence: #0b0b0b; }
.irstrip__licence[data-class='P'] b { font-size: 15px; }

.irstrip__main {
  display: grid;
  flex: 0 1 auto;
  gap: 4px;
  min-width: 0;
  white-space: nowrap;
}

.irstrip__head {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px 12px;
}

/* The official files, unchanged: white lettering on dark, blue on light
   (a champion's hero stays dark in both themes). */
.irstrip__logo {
  flex: 0 0 auto;
  width: 119px;
  height: 22px;
  background: url('/assets/iracing-logo-dark.svg') left center / contain no-repeat;
}

:root[data-theme='light'] .irstrip__logo:not(.ui-dark *) {
  background-image: url('/assets/iracing-logo-light.svg');
}

.irstrip__head .ui-eyebrow {
  letter-spacing: 0.08em;
}

.irstrip__value,
.irstrip__note {
  margin: 0;
  color: var(--c-text-2);
  font-size: 12.5px;
  line-height: 1.2;
}

.irstrip__main .ui-eyebrow,
.irstrip__note {
  white-space: normal;
}

.irstrip__value b {
  color: var(--c-text);
  font-size: 21px;
}

.irstrip__change {
  margin-left: 6px;
  font-weight: 600;
}

.irstrip .is-up {
  color: color-mix(in srgb, var(--bm-green) 60%, var(--c-text));
}

.irstrip .is-down {
  color: color-mix(in srgb, var(--bm-red) 60%, var(--c-text));
}

.irstrip__chart {
  position: relative;
  flex: 1 1 80px;
  max-width: 184px;
  min-width: 64px;
  height: 44px;
  margin: 0 4px 0 auto;
}

.irstrip__chart svg {
  display: block;
  width: 100%;
  height: 100%;
  overflow: visible;
}

.irstrip__chart polyline {
  fill: none;
  stroke: var(--c-accent-text);
  stroke-width: 2;
  stroke-linejoin: round;
  stroke-linecap: round;
  vector-effect: non-scaling-stroke;
}

/* The whole column of a race answers the pointer, not only its dot. */
.irstrip__race {
  position: absolute;
  top: 0;
  bottom: 0;
  padding: 0;
  border: 0;
  border-radius: var(--r-sm);
  background: none;
  cursor: pointer;
  transform: translateX(-50%);
}

.irstrip__race i {
  position: absolute;
  left: 50%;
  width: 9px;
  height: 9px;
  margin: -4.5px 0 0 -4.5px;
  border: 2px solid var(--c-bg);
  border-radius: 50%;
  background: var(--c-accent-text);
  transition: transform var(--dur-2) var(--ease-spring), box-shadow var(--dur-2);
}

.irstrip__race:hover i,
.irstrip__race:focus-visible i {
  box-shadow: 0 0 0 5px color-mix(in srgb, var(--c-accent-text) 30%, transparent);
  transform: scale(1.35);
}

.irstrip__tip {
  position: absolute;
  z-index: 2;
  display: grid;
  gap: 2px;
  width: max-content;
  max-width: 200px;
  margin-bottom: 14px;
  padding: 8px 12px;
  border: 1px solid var(--c-line-strong);
  border-radius: var(--r-md);
  background: var(--c-surface-solid);
  box-shadow: var(--shadow-2);
  color: var(--c-text);
  pointer-events: none;
  translate: var(--shift) 0;
}

.irstrip__tip strong {
  font-size: 16px;
}

.irstrip__tip em {
  margin-left: 8px;
  font-size: 12px;
  font-style: normal;
}

.irstrip__tip span {
  display: -webkit-box;
  overflow: hidden;
  font-size: 12px;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
  overflow-wrap: anywhere;
}

.irstrip__tip small {
  color: var(--c-text-2);
  font-size: 11.5px;
}

@media (max-width: 600px) {
  .irstrip {
    flex-wrap: wrap;
    row-gap: 10px;
  }

  .irstrip__main {
    flex: 1 1 0;
  }

  .irstrip__chart {
    flex-basis: 100%;
    max-width: none;
    height: 40px;
    margin: 0 0 0 6px;
  }
}

@media (prefers-reduced-motion: reduce) {
  .irstrip {
    animation: none;
  }
}
</style>
