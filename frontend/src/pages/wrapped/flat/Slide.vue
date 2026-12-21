<script setup>
import { computed, inject, onMounted, onUnmounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { formatPilotNumber } from '../../../pilotDisplay'
import messages from '../copy'
import { link } from '../release'
import Counter from '../Counter.vue'
import { emWidth } from '../fit'
import { honours } from '../honours'
import MedalArt from '../../../medals/MedalArt.vue'
import { motion } from '../motion'
import { useWrapped } from '../useWrapped'

const props = defineProps({
  kind: { type: String, required: true },
  look: { type: String, required: true },
  getCard: { type: Function, required: true }
})
const { t, locale } = useI18n({ messages })
const data = useWrapped().data
const poster = ref(null)
const runner = ref(null)
const format = n => n.toLocaleString(locale.value)
const readable = name => name.replaceAll('_', ' ')
const fit = (text, whole) => ({
  '--em': (emWidth(text, whole) + .04).toFixed(3),
  '--words': Math.min(3, text.split(/\s+|(?<=-)/).length)
})
const date = value => new Date(value).toLocaleDateString(locale.value, { day: 'numeric', month: 'long', timeZone: 'UTC' })

const number = formatPilotNumber(data.pilot.number)
const title = computed(() => t('titles.' + data.title.key))
const won = computed(() => honours(data.honours || [], locale.value))
const duel = computed(() => {
  if (!data.rival) return null
  const { pilot, ahead, meetings } = data.rival
  // A one-sided loss stays on the bars; the screen-sized figure is the neutral one.
  const close = ahead / meetings >= .4
  return {
    label: t(close ? 'score' : 'meetings'), figure: close ? ahead + ':' + (meetings - ahead) : String(meetings),
    sides: [{ name: data.pilot.name, n: ahead }, { name: pilot.name, n: meetings - ahead }]
  }
})

const WIDTH = 600
const HEIGHT = 300
const ratings = data.trend?.ratings || []
const top = Math.max(...ratings)
const low = Math.min(...ratings)
// The first value is the rating before the first race, not something achieved this season.
const peak = top > ratings[0] ? top : null
const points = ratings.map((v, i) => [i * WIDTH / (ratings.length - 1), top > low ? HEIGHT - (v - low) * HEIGHT / (top - low) : HEIGHT / 2])
const path = points.map(([x, y], i) => (i ? 'L' : 'M') + x + ' ' + y).join(' ')
const place = ([x, y]) => `translate(${x / WIDTH * 100}%, ${y / HEIGHT * 100}%)`

// The slide is built ahead and stays, so its scripted parts follow what is on screen.
const shown = inject('shown', ref(true))
let run
function race() {
  run?.cancel()
  if (shown.value && runner.value && motion.value) {
    const steps = [0]
    points.forEach((p, i) => { if (i) steps.push(steps[i - 1] + Math.hypot(p[0] - points[i - 1][0], p[1] - points[i - 1][1])) })
    run = runner.value.animate([
      ...points.map((p, i) => ({ transform: place(p), offset: steps[i] / steps.at(-1) * .6 })),
      { transform: place(points.at(-1)), offset: 1 }
    ], { duration: 5600, delay: 2200, iterations: Infinity })
  }
}
let drawn = false
async function draw() {
  if (props.kind !== 'title' || drawn || !shown.value) return
  drawn = true
  try {
    const card = await props.getCard()
    // Every colour layer of the screen needs its own copy of the poster.
    const copy = document.createElement('canvas')
    copy.width = card.width
    copy.height = card.height
    copy.getContext('2d', { willReadFrequently: true }).drawImage(card, 0, 0)
    poster.value?.append(copy)
  } catch {
    // The title stays readable and the download button retries the render.
    if (poster.value) poster.value.hidden = true
  }
}
onMounted(() => watch(shown, () => {
  race()
  draw()
}, { immediate: true, flush: 'post' }))
onUnmounted(() => run?.cancel())
</script>

<template>
  <article class="slide" :class="kind" :style="kind === 'honours' ? { '--n': won.length } : null">
    <template v-if="kind === 'cover'">
      <h1 v-if="look === 'slash'" class="figure" :style="fit(number, true)" :aria-label="data.pilot.name + ', № ' + number">{{ number }}</h1>
      <h1 v-else class="words" :style="fit(data.pilot.name)"><span v-for="(word, i) in data.pilot.name.split(/\s+/)" :key="i">{{ word }} </span></h1>
      <p class="mobile">Wrapped {{ data.year }}</p>
    </template>

    <template v-if="kind === 'distance'">
      <h1>{{ t('raced') }}</h1>
      <strong class="figure" :style="fit(format(data.races), true)"><Counter :value="data.races" /></strong>
      <dl>
        <div><dt>{{ t('laps') }}</dt><dd><Counter :value="data.laps" :order="1" /></dd></div>
        <div v-if="data.km"><dt>{{ t('kmAbout') }}</dt><dd><Counter :value="data.km" :order="2" /></dd></div>
      </dl>
    </template>

    <template v-if="kind === 'favorites'">
      <section v-if="data.track">
        <h1>{{ t('favoriteTrack') }}</h1>
        <strong class="words" :style="fit(data.track.name)">{{ data.track.name }}</strong>
        <p>{{ t('starts') }}: {{ data.track.count }}</p>
      </section>
      <section v-if="data.car" class="second">
        <h2>{{ t('favoriteCar') }}</h2>
        <strong class="words" :style="fit(readable(data.car.name))">{{ readable(data.car.name) }}</strong>
        <p>{{ t('starts') }}: {{ data.car.count }}</p>
      </section>
    </template>

    <template v-if="kind === 'best'">
      <h1>{{ t('best') }}</h1>
      <strong class="figure" :style="fit('P' + data.best.position, true)">P{{ data.best.position }}</strong>
      <div class="row">
        <p><b>{{ data.best.race.name }}</b><br>{{ data.best.race.track }}, {{ date(data.best.race.date) }}</p>
        <dl>
          <div v-if="data.best.grid"><dt>{{ t('grid') }}</dt><dd>P{{ data.best.grid }}</dd></div>
          <div v-if="data.wins"><dt>{{ t('wins') }}</dt><dd>{{ data.wins }}</dd></div>
          <div v-if="data.podiums"><dt>{{ t('podiums') }}</dt><dd>{{ data.podiums }}</dd></div>
        </dl>
      </div>
    </template>

    <template v-if="kind === 'rival'">
      <h1>{{ t('rival') }}: <RouterLink :to="link(data.rival.pilot.id, data.year)">{{ data.rival.pilot.name }}</RouterLink></h1>
      <strong class="figure" :style="fit(duel.figure, true)">{{ duel.figure }}</strong>
      <p>{{ duel.label }}</p>
      <div class="lanes">
        <div v-for="(side, i) in duel.sides" :key="i" class="lane">
          <span>{{ side.name }}</span><b>{{ side.n }}</b>
          <div class="rail"><i :style="{ '--share': side.n / data.rival.meetings }"></i></div>
        </div>
      </div>
    </template>

    <template v-if="kind === 'trend'">
      <div>
        <h1>{{ t(peak ? 'peakRating' : 'trend') }}, {{ data.trend.game }}</h1>
        <strong v-if="peak" class="figure" :style="fit(format(peak), true)"><Counter :value="peak" /></strong>
        <dl>
          <div><dt>{{ t('start') }}</dt><dd>{{ format(ratings[0]) }}</dd></div>
          <div><dt>{{ t('end') }}</dt><dd>{{ format(ratings.at(-1)) }}</dd></div>
        </dl>
      </div>
      <div class="chart">
        <div class="trace"><svg :viewBox="`0 0 ${WIDTH} ${HEIGHT}`" role="img" :aria-label="ratings.join(' → ')">
          <path :d="path" fill="none" stroke="currentColor" stroke-width="9" />
        </svg></div>
        <div class="dot" :style="{ transform: place(points.at(-1)) }"><i></i></div>
        <div v-if="motion" ref="runner" class="dot run"><i></i></div>
      </div>
    </template>

    <template v-if="kind === 'honours'">
      <div>
        <h1>{{ t(won.length > 1 ? 'honours' : 'honour') }}</h1>
        <section v-for="item in won" :key="item.code">
          <strong class="words" :style="fit(item.name)"><template v-for="word in item.name.split(' ')" :key="word"><span>{{ word }}</span>{{ ' ' }}</template></strong>
          <p v-if="item.detail">{{ item.detail }}</p>
        </section>
      </div>
      <div class="medals"><MedalArt v-for="item in won" :key="item.code" :code="item.code" /></div>
    </template>

    <template v-if="kind === 'title'">
      <div>
        <h1>{{ t('title') }}</h1>
        <strong class="words" :style="fit(title)">{{ title }}</strong>
        <p>{{ t('reasons.' + data.title.key, { n: data.title.value }) }}</p>
        <small v-if="data.title.key in messages.ru.thresholds">{{ t('rule', { text: t('thresholds.' + data.title.key) }) }}</small>
      </div>
      <div ref="poster" class="poster" role="img" :aria-label="data.pilot.name + ', ' + title"></div>
    </template>
  </article>
</template>

<style scoped>
.slide { min-width: 0; width: 100%; }
h1, h2 { margin: 0; font: 600 clamp(18px, 1.55cqw, 30px)/1.2 var(--font-display); letter-spacing: -.015em; text-transform: none; }
strong { display: block; }
p { margin: 0; max-width: 52ch; }
a { color: inherit; text-decoration-thickness: 2px; text-underline-offset: 5px; }
/* Sizes come from the measured width of each text, see fit.js. */
.slide .figure {
  width: fit-content; white-space: nowrap; font: 900 min(var(--tall, 52cqh), calc(var(--span, 88cqw) / var(--em)))/.98 var(--font-display);
  letter-spacing: -.025em; margin: 1cqh 0 2cqh -.04em; font-variant-numeric: tabular-nums;
}
.slide .words {
  font: 900 min(var(--cap, 11cqw), calc(var(--span, 62cqw) / var(--em)), calc(var(--deep, 50cqh) / var(--words)))/1.02 var(--font-display);
  letter-spacing: -.025em; margin: 1.4cqh 0 1.6cqh -.03em; overflow-wrap: anywhere;
}
dl { display: flex; gap: 2cqh 5cqw; margin: 0; }
dt { margin-bottom: 4px; }
dd { margin: 0; font: 700 clamp(26px, 3cqw, 58px)/1.05 var(--font-display); letter-spacing: -.02em; font-variant-numeric: tabular-nums; }
.mobile { display: none; }

.slide.cover .figure { --tall: 66cqh; --span: 90cqw; margin-inline: auto; font-variant-numeric: normal; }
h1.words span { display: block; }
.cover .words { --cap: 10.5cqw; --deep: 46cqh; --span: 58cqw; }
.favorites { display: grid; gap: 6cqh; }
.favorites .words { --deep: 27cqh; --cap: 10cqw; --span: 68cqw; }
.favorites .second .words { --deep: 19cqh; --cap: 5cqw; }
.row { display: flex; justify-content: space-between; align-items: end; gap: 3cqh 4cqw; }
.row b { font: 700 1.15em/1.4 var(--font-display); }
.rival .figure { --tall: 40cqh; }
.lanes { display: grid; grid-template-columns: 1fr 1fr; gap: 4cqw; margin-top: 3.5cqh; }
.lane { display: grid; grid-template-columns: 1fr auto; align-items: baseline; gap: 8px 12px; }
.lane b { font: 700 clamp(22px, 2cqw, 38px)/1 var(--font-display); }
/* Two slashes racing: the line is the full distance, the bar is the share. */
.rail { grid-column: 1 / -1; height: clamp(18px, 3cqh, 32px); border-bottom: 2px solid currentColor; overflow: hidden; transform: skewX(-25deg); }
.rail i { display: block; height: 100%; background: currentColor; transform: scaleX(var(--share)); transform-origin: 0 0; }
.trend { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); gap: 5cqw; align-items: center; }
.trend .figure { --tall: 34cqh; --span: 40cqw; }
/* Twice as wide as high, so on a very wide screen the height is the limit. */
.chart { position: relative; margin: 10px; width: calc(100% - 20px); max-width: 140cqh; justify-self: end; }
svg { display: block; width: 100%; overflow: visible; }
.trace { overflow: hidden; margin: -10px; padding: 10px; }
.dot { position: absolute; inset: 0; pointer-events: none; }
.dot i { position: absolute; width: 26px; height: 26px; left: -13px; top: -13px; border-radius: 50%; background: currentColor; }
.dot.run i { width: 22px; height: 22px; left: -11px; top: -11px; background: var(--bg); border: 5px solid currentColor; box-sizing: border-box; }
.title { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 5cqw; align-items: center; }
.title .words { --cap: 7cqw; --span: 52cqw; --deep: 40cqh; }
.honours { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 4cqw; align-items: center; }
.honours .words { --cap: 7.5cqw; --span: 49cqw; --deep: calc(54cqh / var(--n)); }
/* «Ле-Мана» stays whole. */
.honours .words span { white-space: nowrap; }
.honours p { font: 600 clamp(18px, 1.55cqw, 30px)/1.2 var(--font-display); }
.honours section + section { margin-top: 4cqh; }
/* The pictures are 320px wide, so they stop growing before they blur. Like the poster, one copy lies over the stripes. */
.medals { position: relative; z-index: 2; display: flex; }
.medals :deep(.medal) { width: auto; height: min(64cqh, 720px, calc(50cqw / var(--n))); }
small { display: block; margin-top: 10px; font-size: .8em; }
/* The poster keeps its own colours, so one copy lies over the stripes. */
.poster { position: relative; z-index: 2; width: min(30cqw, 52cqh); aspect-ratio: 4 / 5; box-shadow: 0 0 0 2px var(--fg); }
.poster:empty { visibility: hidden; }
.poster :deep(canvas) { display: block; width: 100%; }

/* One entrance: everything arrives along the stripe, the main figure first. */
.motion .slide :is(.figure, .words) { animation: along .7s calc(var(--late) + .12s) cubic-bezier(.16,.8,.24,1) backwards; }
.motion .slide :is(h1:not(.figure, .words), h2, p, small, dl, .lane, .poster, .medals) { animation: along .6s calc(var(--late) + .26s) cubic-bezier(.16,.8,.24,1) backwards; }
@keyframes along { from { opacity: 0; transform: translate(-3.7cqh, 8cqh); } }
.motion .rail i { animation: fill 1s calc(var(--late) + .4s) cubic-bezier(.3,.6,.15,1) backwards; }
@keyframes fill { from { transform: scaleX(0); } }
.motion .trace, .motion .trace svg { animation: 1.3s calc(var(--late) + .25s) cubic-bezier(.45,.1,.2,1) backwards; }
.motion .trace { animation-name: open; }
.motion .trace svg { animation-name: shut; }
@keyframes open { from { transform: translateX(-100%); } to { transform: translateX(0); } }
@keyframes shut { from { transform: translateX(100%); } to { transform: translateX(0); } }
.motion .dot:not(.run) i { animation: show .2s calc(var(--late) + 1.35s) backwards; }
.motion .dot.run i { animation: show .2s 2.2s backwards; }
@keyframes show { from { opacity: 0; } }

@container (max-width: 720px) {
  .slide .figure { --tall: 34cqh; --span: 90cqw; }
  .slide .words { --span: 88cqw; }
  .mobile { display: block; font: 600 19px var(--font-display); }
  .slide.cover .figure { --tall: 40cqh; }
  .cover .words { --cap: 17cqw; --deep: 36cqh; }
  .favorites { gap: 4.5cqh; }
  .favorites .words { --cap: 15cqw; --deep: 24cqh; }
  .favorites .second .words { --cap: 9.5cqw; --deep: 18cqh; }
  .row { flex-direction: column; align-items: start; }
  .slide.rival .figure { --tall: 27cqh; }
  .lanes { grid-template-columns: 1fr; gap: 2cqh; margin-top: 2.5cqh; }
  .trend { grid-template-columns: minmax(0, 1fr); gap: 4cqh; }
  .slide.trend .figure { --tall: 20cqh; --span: 88cqw; }
  .chart { max-width: 56cqh; justify-self: start; }
  .honours { grid-template-columns: minmax(0, 1fr); gap: 3cqh; }
  .honours .words { --cap: 12cqw; --span: 88cqw; --deep: calc(30cqh / var(--n)); }
  .honours section + section { margin-top: 2cqh; }
  .medals { justify-content: center; }
  .medals :deep(.medal) { height: min(35cqh, calc(108cqw / var(--n))); }
  .title { grid-template-columns: minmax(0, 1fr); gap: 3cqh; }
  .title .words { --cap: 10.8cqw; --deep: 22cqh; }
  .poster { width: min(60cqw, 29cqh); }
}
</style>
