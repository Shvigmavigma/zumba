<script setup>
import { computed, onMounted, onUnmounted, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import messages from './copy'
import { link } from './release'
import Counter from './Counter.vue'
import Shine from './Shine.vue'
import { emWidth } from './fit'
import { honours } from './honours'
import { motion } from './motion'

const props = defineProps({
  data: { type: Object, required: true },
  kind: { type: String, required: true },
  getCard: { type: Function, required: true }
})
const { t, locale } = useI18n({ messages })
const poster = ref(null)
const runner = ref(null)
const format = n => n.toLocaleString(locale.value)
// Skewed type leans past its box, hence the small allowance.
const fit = (text, whole) => ({
  '--em': (emWidth(text, whole) + (whole ? .06 : .22)).toFixed(3),
  // Worst-case line count of a name, capped so short words do not shrink it needlessly.
  '--words': Math.min(3, text.split(/\s+|(?<=-)/).length)
})
// Mod folder names such as RSS_GTM_HYPERION_V8 need places to wrap.
const readable = name => name.replaceAll('_', ' ')

const title = computed(() => t('titles.' + props.data.title.key))
const won = computed(() => honours(props.data.honours || [], locale.value))
const words = computed(() => {
  let offset = 0
  return title.value.split(' ').map(text => {
    const word = { text, offset }
    offset += text.length
    return word
  })
})
const totals = computed(() => ['races', 'laps', 'km'].filter(key => props.data[key]))
const amount = key => (key === 'km' ? '≈' : '') + format(props.data[key])
// Laps and kilometres share the size that fits the longer of the two.
const totalFit = computed(() => fit(totals.value.slice(1).map(amount).sort((a, b) => b.length - a.length)[0] || '0', true))
const scores = computed(() => {
  const { pilot, ahead, meetings } = props.data.rival
  return [{ name: props.data.pilot.name, n: ahead }, { name: pilot.name, n: meetings - ahead }]
})
// A one-sided loss keeps its score on the lanes, but the screen-sized figure stays neutral.
const duel = computed(() => {
  const [own, rival] = scores.value
  return own.n / props.data.rival.meetings >= .4
    ? { label: t('score'), text: own.n + ':' + rival.n }
    : { label: t('meetings'), text: String(props.data.rival.meetings) }
})

const CHART = { width: 560, height: 250, pad: 10 }
const ratings = computed(() => props.data.trend?.ratings || [])
const top = computed(() => Math.max(...ratings.value))
// The first point is the rating before the season's first race. It is not an achieved peak.
const peak = computed(() => top.value > ratings.value[0] ? top.value : null)
const points = computed(() => {
  const values = ratings.value
  const min = Math.min(...values)
  const range = top.value - min
  return values.map((v, i) => [
    i * CHART.width / (values.length - 1),
    range ? CHART.height - CHART.pad - 18 - (v - min) * (CHART.height - 2 * CHART.pad - 18) / range : CHART.height / 2
  ])
})
const path = computed(() => points.value.map(([x, y], i) => (i ? 'L' : 'M') + x + ' ' + y).join(' '))
const place = ([x, y]) => `translate(${x / CHART.width * 100}%, ${y / CHART.height * 100}%)`

let run
function runAlongChart() {
  if (!runner.value || !motion.value || points.value.length < 2) return
  const steps = [0]
  points.value.reduce((a, b) => {
    steps.push(steps.at(-1) + Math.hypot(b[0] - a[0], b[1] - a[1]))
    return b
  })
  const share = .62 // the rest of the loop is a pause
  const frames = points.value.map((point, i) => ({
    transform: place(point), opacity: 1, offset: steps[i] / steps.at(-1) * share
  }))
  const end = place(points.value.at(-1))
  run = runner.value.animate([...frames, { transform: end, opacity: 0, offset: share + .05 }, { transform: end, opacity: 0, offset: 1 }],
    { duration: 5200, delay: 1900, iterations: Infinity, fill: 'backwards' })
}

const formattedDate = date => new Date(date).toLocaleDateString(locale.value, {
  day: 'numeric', month: 'long', year: 'numeric', timeZone: 'UTC'
})
onMounted(async () => {
  runAlongChart()
  if (props.kind !== 'title') return
  try {
    const canvas = await props.getCard()
    poster.value?.append(canvas)
  } catch {
    // The title remains readable and the download button retries the render.
    if (poster.value) poster.value.hidden = true
  }
})
onUnmounted(() => run?.cancel())
</script>

<template>
  <article :class="[kind, { animate: motion }]">
    <h1 class="in">{{ t(kind) }}</h1>

    <template v-if="kind === 'distance'">
      <dl>
        <div v-for="(field, i) in totals" :key="field" class="in" :class="i ? 'total' : 'lead'" :style="{ '--beat': i + 1 }">
          <dt>{{ t(field) }}</dt>
          <dd :style="i ? totalFit : fit(amount(field), true)">
            <span v-if="!i" class="idle"><Shine :text="format(data[field])"><Counter :value="data[field]" /></Shine></span>
            <template v-else>{{ field === 'km' ? '≈' : '' }}<Counter :order="i" :value="data[field]" /></template>
          </dd>
          <i v-if="i" class="beam" :style="{ '--order': i }" aria-hidden="true"></i>
        </div>
      </dl>
      <p v-if="data.km" class="in note" style="--beat: 4">{{ t('estimate') }}</p>
    </template>

    <template v-if="kind === 'favorites'">
      <section v-if="data.track" class="in" style="--beat: 1">
        <p>{{ t('track') }} · {{ t('starts') }} {{ data.track.count }}</p>
        <strong class="name" :style="fit(data.track.name)"><Shine :text="data.track.name" /></strong>
      </section>
      <section v-if="data.car" class="in slab" style="--beat: 3">
        <p>{{ t('car') }} · {{ t('starts') }} {{ data.car.count }}</p>
        <strong class="name" :style="fit(readable(data.car.name))">{{ readable(data.car.name) }}</strong>
      </section>
    </template>

    <template v-if="kind === 'best'">
      <strong class="mega" :style="fit('P' + data.best.position, true)"><span class="idle"><Shine :text="'P' + data.best.position" /></span></strong>
      <h2 class="in" style="--beat: 3">{{ data.best.race.name }}</h2>
      <p class="in" style="--beat: 4">{{ data.best.race.track }} · {{ formattedDate(data.best.race.date) }}</p>
      <p v-if="data.best.grid" class="in" style="--beat: 5">{{ t('grid') }} · P{{ data.best.grid }}</p>
      <p v-if="data.podiums" class="in tally" style="--beat: 6">
        <span v-if="data.wins">{{ t('wins') }} <b>{{ data.wins }}</b></span><span>{{ t('podiums') }} <b>{{ data.podiums }}</b></span>
      </p>
    </template>

    <template v-if="kind === 'rival'">
      <RouterLink class="in" style="--beat: 1" :to="link(data.rival.pilot.id, data.year)">
        <strong class="name" :style="fit(data.rival.pilot.name)">{{ data.rival.pilot.name }}</strong>
      </RouterLink>
      <strong class="mega" :style="fit(duel.text, true)"><span class="idle"><Shine :text="duel.text" /></span></strong>
      <p class="in" style="--beat: 3">{{ duel.label }}<template v-if="duel.label !== t('meetings')"> · {{ t('meetings') }} {{ data.rival.meetings }}</template></p>
      <div v-for="(score, i) in scores" :key="i" class="lane in" :style="{ '--beat': 4 + i }">
        <span>{{ score.name }}</span><b>{{ score.n }}</b>
        <div class="rail"><div :style="{ width: score.n / data.rival.meetings * 100 + '%' }"></div></div>
      </div>
    </template>

    <template v-if="kind === 'trend'">
      <p class="in" style="--beat: 1"><template v-if="peak">{{ t('peak') }} · </template>{{ data.trend.game }}</p>
      <strong v-if="peak" class="mega" :style="fit(format(peak), true)"><span class="idle"><Shine :text="format(peak)"><Counter :value="peak" /></Shine></span></strong>
      <div class="chart">
        <svg :viewBox="`0 0 ${CHART.width} ${CHART.height}`" role="img" :aria-label="ratings.join(' → ')">
          <defs>
            <clipPath id="rating-reveal"><rect class="trace" x="-4" y="-4" :width="CHART.width + 8" :height="CHART.height + 8" /></clipPath>
            <linearGradient id="rating-fill" x2="0" y2="1"><stop stop-color="#a4e7ff" stop-opacity=".42" /><stop offset="1" stop-color="#a4e7ff" stop-opacity="0" /></linearGradient>
          </defs>
          <g clip-path="url(#rating-reveal)">
            <path :d="`${path} L${CHART.width} ${CHART.height} L0 ${CHART.height} Z`" fill="url(#rating-fill)" />
            <path :d="path" stroke="var(--ice)" stroke-linejoin="round" fill="none" stroke-width="7" />
          </g>
        </svg>
        <div class="marker last" :style="{ transform: place(points.at(-1)) }" aria-hidden="true"><i></i></div>
        <div v-if="motion" ref="runner" class="marker" aria-hidden="true"><i></i></div>
      </div>
      <dl>
        <div class="in" style="--beat: 4"><dt>{{ t('start') }}</dt><dd><Counter :value="ratings[0]" /></dd></div>
        <div class="in" style="--beat: 5"><dt>{{ t('end') }}</dt><dd><Counter :order="1" :value="ratings.at(-1)" /></dd></div>
      </dl>
    </template>

    <template v-if="kind === 'honours'">
      <section v-for="(item, i) in won" :key="item.code" class="in" :style="{ '--beat': i * 2 + 1 }">
        <strong class="name" :style="fit(item.name)">{{ item.name }}</strong>
        <p v-if="item.detail">{{ item.detail }}</p>
      </section>
    </template>

    <template v-if="kind === 'title'">
      <strong class="name" :aria-label="title" :style="fit(title)">
        <template v-for="(word, i) in words" :key="i">
          <span class="word" aria-hidden="true">
            <span v-for="(letter, j) in word.text" :key="j" class="letter" :data-letter="letter"
              :style="{ '--order': word.offset + j }">{{ letter }}</span>
          </span>{{ ' ' }}
        </template>
      </strong>
      <p class="in" style="--beat: 10">{{ t('reasons.' + data.title.key, { n: data.title.value }) }}</p>
      <div ref="poster" class="poster" role="img" :aria-label="data.pilot.name + ' · ' + title"></div>
      <small v-if="data.title.key in messages.ru.thresholds" class="in" style="--beat: 18">{{ t('rule', { text: t('thresholds.' + data.title.key) }) }}</small>
    </template>
  </article>
</template>

<style scoped>
article { width: 100%; max-width: min(60vw, 840px); container-type: inline-size; overflow-wrap: anywhere; }
h1, h2 { font: 650 clamp(18px, 1.9vw, 30px)/1.2 var(--font-display); margin: 0 0 16px; }
h2 { margin: 18px 0 10px; }
strong, dd { display: block; font: 800 1em/1 var(--font-display); color: var(--ice); letter-spacing: -.03em; font-variant-numeric: tabular-nums; }
p, dt { color: #e2e8fa; font-size: clamp(15px, 1.3vw, 20px); margin: 10px 0; max-width: 46ch; }
dl { margin: 0; }
dd { margin: 0; white-space: nowrap; }
a { display: block; width: fit-content; max-width: 100%; text-decoration-color: var(--ice); text-underline-offset: 6px; }

/* Type is sized from the measured width of its own text, see fit.js. */
.mega, .lead dd {
  width: fit-content; white-space: nowrap; font-weight: 900; letter-spacing: -.05em; transform: skewX(var(--tilt)); transform-origin: 0 100%;
  font-size: min(var(--tall, 36svh), calc(100cqw / var(--em)));
}
.name { font-size: min(var(--cap, 15cqw), calc(100cqw / var(--em))); line-height: 1.04; text-wrap: balance; }
.idle { position: relative; display: inline-block; isolation: isolate; }

.distance { --tall: 32svh; }
.distance dl { display: grid; grid-template-columns: 1fr 1fr; gap: 12px 5cqw; }
.lead { grid-column: 1 / -1; }
.total { position: relative; padding-bottom: 16px; }
.total dd { font-size: min(12svh, calc(47cqw / var(--em))); color: white; }
.note { color: var(--dim); font-size: 13px; }
.beam { position: absolute; inset: auto 0 0; height: 2px; overflow: hidden; background: var(--line); }

.favorites .name { --cap: min(24cqw, 20svh, calc(26svh / var(--words))); }
.slab { position: relative; width: fit-content; min-width: 84cqw; margin-top: 5svh; padding: 20px 7cqw 24px 0; isolation: isolate; }
.slab::before { content: ''; position: absolute; z-index: -1; inset: 0 -100vw 0 -2cqw; transform: skewX(var(--tilt)); background: linear-gradient(90deg, var(--ice) 0 8px, var(--blue) 8px); }
.slab > * { margin-left: 7cqw; }
.slab p { margin-top: 0; }
.favorites .slab .name { --cap: min(11cqw, calc(17svh / var(--words))); color: white; }

.best h2 { font-size: clamp(18px, 2vw, 30px); }
.tally { display: flex; flex-wrap: wrap; align-items: baseline; gap: 4px 28px; }
.tally b { margin-left: 6px; font: 800 1.9em var(--font-display); color: white; }

.rival { --tall: 26svh; }
.rival .name { --cap: min(9cqw, calc(12svh / var(--words))); }
.rival .mega { margin-top: 20px; color: white; --glint: var(--ice); }
.lane { display: grid; grid-template-columns: 1fr auto; align-items: baseline; gap: 4px 12px; margin-top: 12px; font-size: clamp(14px, 1.2vw, 18px); }
.lane b { font: 800 1.5em var(--font-display); color: white; }
.rail { grid-column: 1 / -1; margin: 0 4px; background: #060d2a; outline: 1px solid #8ab3ff66; transform: skewX(var(--tilt)); }
.rail div { position: relative; overflow: hidden; height: clamp(26px, 2.6vw, 40px); background: linear-gradient(90deg, var(--blue), #488aff); box-shadow: inset -4px 0 white; transform-origin: left; }
.lane:last-child .rail div { background: linear-gradient(90deg, #78d5ff, #fff); }

.trend { --tall: 22svh; }
.chart { position: relative; width: 100%; max-width: 56svh; margin: 14px 0 18px; }
svg { width: 100%; display: block; overflow: visible; }
.marker { position: absolute; inset: 0; pointer-events: none; }
.marker i { position: absolute; left: -6px; top: -6px; width: 12px; height: 12px; border-radius: 50%; background: white; box-shadow: 0 0 14px 4px #a4e7ffb0; }
.marker.last i { background: var(--ice); box-shadow: none; }
.trend dl { display: flex; gap: 6cqw; }
.trend dl div { display: flex; flex-direction: column-reverse; }
.trend dd { font-size: min(9cqw, 46px); color: white; }
.trend dt { margin: 4px 0 0; }

.title { max-width: none; display: grid; grid-template-columns: minmax(0, 1fr) auto; grid-template-rows: 1fr auto auto 1fr; column-gap: 4vw; --cap: 6.6cqw; }
.title h1 { align-self: end; }
.title > :not(.poster) { grid-column: 1; }
.honours .name { --cap: min(12cqw, calc(16svh / var(--words))); }
.honours section + section { margin-top: 4svh; }
.title .name { line-height: 1.08; }
small { align-self: start; color: var(--dim); font-size: 12px; line-height: 1.4; }
.word, .letter { display: inline-block; }
.letter { position: relative; }
.poster {
  position: relative; grid-column: 2; grid-row: 1 / 5; align-self: center; overflow: hidden;
  width: min(33vw, 48svh, 450px); aspect-ratio: 4/5;
  box-shadow: 0 18px 60px #01041688; outline: 1px solid #a4e7ff59;
}
.poster:empty { visibility: hidden; }
.poster :deep(canvas) { width: 100%; display: block; }

/* Entrances. Idle loops live on inner wrappers and pseudo-elements, never on these boxes. */
.animate .in {
  animation: cascade .42s var(--ease-out) backwards;
  animation-delay: calc(var(--wipe) * .3 + var(--beat, 0) * 55ms);
}
.animate .mega { animation: punch .56s calc(var(--wipe) * .42) var(--ease-out) backwards; }
@keyframes cascade { from { transform: translate(-7px, 33px); opacity: 0; } }
@keyframes punch {
  from { transform: translate(-7px, 33px) skewX(var(--tilt)) scale(.75); opacity: 0; }
  48% { transform: translate(0, 0) skewX(var(--tilt)) scale(1.07); }
  72% { transform: translate(0, 0) skewX(var(--tilt)) scale(.98); }
  to { transform: translate(0, 0) skewX(var(--tilt)) scale(1); }
}
.animate .rail div { animation: sprint .9s .5s cubic-bezier(.35,.03,.12,1) backwards; }
.animate .trace { animation: sprint 1.3s .5s cubic-bezier(.35,.03,.12,1) backwards; }
.animate .lane:last-child .rail div { animation-timing-function: cubic-bezier(.2,.35,.3,1); }
.animate .letter { animation: stamp .3s calc(.34s + var(--order) * 38ms) var(--ease-out) backwards; }
.animate .poster { animation: finish .62s 1.18s var(--ease-out) backwards; }
.animate .marker.last { animation: appear .3s 1.6s backwards; }
@keyframes sprint { from { transform: scaleX(0); } }
@keyframes stamp {
  from { transform: translate(.15em,-.7em) scale(1.7); opacity: 0; }
  62% { transform: scale(.93); opacity: 1; }
}
@keyframes finish { from { opacity: 0; transform: translate(-6%,22%) scale(.91); } }
@keyframes appear { from { opacity: 0; } }

/* Idle motion: transform and opacity only. The figure breathes with light, not
   size: Firefox snaps slowly scaled glyphs to pixels, which shows as jerks. */
.animate .idle { animation: breathe 1.9s 1.6s ease-in-out infinite alternate; }
.animate .idle::before {
  content: ''; position: absolute; z-index: -1; inset: -24% -14%; opacity: .25;
  background: radial-gradient(closest-side, #6aa4ffd0, #4d8dff50 55%, transparent);
  animation: glow 1.9s 1.6s ease-in-out infinite alternate;
}
@keyframes breathe { from { opacity: .86; } to { opacity: 1; } }
@keyframes glow { from { opacity: .2; transform: scale(.92); } to { opacity: 1; transform: scale(1.08); } }
.animate .beam::before, .animate .rail div::before, .animate .poster::after {
  content: ''; position: absolute; inset-block: 0; left: 0; width: 30%;
  background: linear-gradient(90deg, transparent, var(--beam, white), transparent);
  animation: pass 4.2s calc(1.6s + var(--order, 0) * .35s) ease-in-out infinite backwards;
}
.animate .lane:last-child .rail div::before { --beam: #3f86ff; animation-delay: 2s; }
.animate .poster::after { --beam: #ffffff6b; width: 45%; animation-duration: 5.5s; animation-delay: 2.8s; }
@keyframes pass { from { transform: translateX(-110%) skewX(-12deg); } 55%, to { transform: translateX(380%) skewX(-12deg); } }
.animate .marker.last i::before {
  content: ''; position: absolute; inset: 0; border-radius: 50%; background: var(--ice);
  animation: ping 1.8s 1.9s ease-out infinite backwards;
}
@keyframes ping { from { transform: scale(1); opacity: .8; } to { transform: scale(4.2); opacity: 0; } }
.animate .letter::after {
  content: attr(data-letter); position: absolute; inset: 0; color: white; opacity: 0;
  animation: flash 5.5s calc(2.4s + var(--order) * 55ms) ease-in-out infinite;
}
@keyframes flash { 5% { opacity: 1; } 13%, to { opacity: 0; } }

@media (max-width: 720px) {
  article { max-width: 100%; }
  p, dt { margin: 7px 0; }
  .rail { margin-inline: 3px; }
  .title { display: flex; flex-direction: column; --cap: 12.4cqw; }
  .title h1 { align-self: start; margin-bottom: 10px; }
  .poster { align-self: center; width: min(62vw, max(120px, calc(80svh - 390px))); margin: 10px 0 12px; }
}
@media (max-width: 720px) and (max-height: 660px) {
  h1 { margin-bottom: 8px; }
  h2 { margin: 8px 0 4px; font-size: 16px; }
  p, dt { margin: 4px 0; font-size: 14px; }
  .distance, .best { --tall: 24svh; }
  .rival, .trend { --tall: 17svh; }
  .rival .mega { margin-top: 8px; }
  .lane { margin-top: 5px; }
  .rail div { height: 16px; }
  .chart { width: 78%; margin: 8px 0; }
  .total dd { font-size: min(8svh, calc(47cqw / var(--em))); }
  .slab { margin-top: 14px; padding-block: 12px; }
  .favorites .name { --cap: 13cqw; }
  .title { --cap: 9cqw; }
  .poster { margin: 4px 0 6px; }
}
</style>
