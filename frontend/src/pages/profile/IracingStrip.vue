<script setup>
// iRacing's own licence and iRating in the profile hero, next to the league's
// rank (RankStrip): read from the results file of the pilot's last league race.
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { iratingHistory, iratingLine } from '../../iracing'
import { formatShortDate } from '../../timezone'

const props = defineProps({
  /** `iracing` of GET /users/{id}/analytics; null before the first race. */
  stats: { type: Object, default: null }
})

const { t, n } = useI18n()
const history = computed(() => iratingHistory(props.stats))
const line = computed(() => iratingLine(history.value))
const change = computed(() => (line.value.length ? history.value.at(-1).irating - history.value[0].irating : 0))
</script>

<template>
  <div class="irstrip">
    <span v-if="stats?.license_class" class="irstrip__licence" :data-class="stats.license_class" role="img" :aria-label="t('iracing.stats.licence', { value: `${stats.license_class} ${stats.safety_rating.toFixed(2)}` })" :title="t('iracing.stats.licence', { value: `${stats.license_class} ${stats.safety_rating.toFixed(2)}` })">
      <b>{{ stats.license_class }}</b>
      <span class="ui-num">{{ stats.safety_rating.toFixed(2) }}</span>
    </span>
    <div class="irstrip__main">
      <span class="ui-eyebrow">iRacing<template v-if="stats?.license_category"> · {{ stats.license_category }}</template></span>
      <p v-if="stats && stats.irating !== null" class="irstrip__value">
        <b class="ui-num">{{ n(stats.irating) }}</b> iRating
        <span v-if="change" class="irstrip__change ui-num" :class="change > 0 ? 'is-up' : 'is-down'" :title="t('iracing.stats.since', { date: formatShortDate(history[0].recorded_at) })">{{ change > 0 ? '+' : '' }}{{ n(change) }}</span>
      </p>
      <p class="irstrip__note">{{ stats ? t('iracing.stats.asOf', { date: formatShortDate(stats.recorded_at) }) : t('iracing.stats.empty') }}</p>
    </div>
    <div v-if="line.length" class="irstrip__chart" role="img" :aria-label="t('iracing.stats.chart', { from: n(history[0].irating), to: n(history.at(-1).irating) })">
      <svg viewBox="0 0 100 100" preserveAspectRatio="none" aria-hidden="true"><polyline :points="line.map((point) => `${point.x},${point.y}`).join(' ')" /></svg>
      <i :style="{ top: `${line.at(-1).y}%` }"></i>
    </div>
  </div>
</template>

<style scoped>
.irstrip {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 12px 18px 12px 12px;
  border: 1px solid var(--c-line-strong);
  border-radius: var(--r-lg);
  background: color-mix(in srgb, var(--c-surface-solid) 60%, transparent);
  -webkit-backdrop-filter: blur(12px);
  backdrop-filter: blur(12px);
  animation: irstrip-in var(--dur-3) var(--ease-out);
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

.irstrip__main {
  display: grid;
  flex: 1 1 auto;
  gap: 5px;
  min-width: 0;
  white-space: nowrap;
}

.irstrip__value,
.irstrip__note {
  margin: 0;
  color: var(--c-text-2);
  font-size: 12.5px;
}

.irstrip__main .ui-eyebrow,
.irstrip__note {
  white-space: normal;
}

.irstrip__value b {
  color: var(--c-text);
  font-size: 19px;
}

.irstrip__change {
  margin-left: 6px;
  font-weight: 600;
}

.irstrip__change.is-up {
  color: color-mix(in srgb, var(--bm-green) 60%, var(--c-text));
}

.irstrip__change.is-down {
  color: color-mix(in srgb, var(--bm-red) 60%, var(--c-text));
}

.irstrip__chart {
  position: relative;
  flex: 0 1 96px;
  min-width: 56px;
  height: 40px;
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

.irstrip__chart i {
  position: absolute;
  left: 100%;
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--c-accent-text);
  transform: translate(-50%, -50%);
}

@media (max-width: 600px) {
  .irstrip__chart {
    display: none;
  }
}

@media (prefers-reduced-motion: reduce) {
  .irstrip {
    animation: none;
  }
}
</style>
