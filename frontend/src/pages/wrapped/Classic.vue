<script setup>
import { computed, onUnmounted, ref, toRefs, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { ArrowUpRight, ArrowLeft, ArrowRight, Download, RotateCcw } from 'lucide-vue-next'
import { formatPilotNumber } from '../../pilotDisplay'
import messages from './copy'
import League from './League.vue'
import Slide from './Slide.vue'
import { createCard } from './card'
import { motion } from './motion'
import { useParallax, usePauseWhenHidden } from './ambient'
import { link } from './release'
import { cardCache, useWrapped } from './useWrapped'
import Shine from './Shine.vue'

const { t, locale } = useI18n({ messages })
const wrapped = useWrapped()
const { id, jump, step, load, touchstart, touchend } = wrapped
const { data, status, index, backward, saving, failed, slides, last } = toRefs(wrapped)
const getCard = cardCache(() => createCard(data.value, t, locale.value))
const save = () => wrapped.save(getCard)
const ribbons = ref(null)
useParallax(ribbons)
usePauseWhenHidden()

// The wipe covers the viewport at 28%. Start the slide cascade at that beat.
const wipeMs = { cover: 800, distance: 940, favorites: 820, best: 820, rival: 860, trend: 960, honours: 900, title: 1080 }
const duration = computed(() => wipeMs[slides.value[index.value]])
// The backdrop is rearranged while the wipe hides it, so nothing jumps or repaints in view.
const scene = ref(index.value)
let sceneTimer
watch(index, next => {
  clearTimeout(sceneTimer)
  if (motion.value) sceneTimer = setTimeout(() => { scene.value = next }, duration.value * .28)
  else scene.value = next
})
// A taller next slide must not stretch the one that is leaving.
function freeze(el) {
  el.style.height = el.offsetHeight + 'px'
}
onUnmounted(() => clearTimeout(sceneTimer))
</script>

<template>
  <main class="wrap" :class="{ story: id, inner: scene > 0, motion, backward }" :data-slide="slides[scene]" :style="id && data ? { '--out': duration + 'ms' } : null">
    <div class="art" aria-hidden="true">
      <div ref="ribbons" class="ribbons"><i></i><i></i><i></i><b></b><b></b><b></b></div>
    </div>
    <header class="bar">
      <RouterLink to="/" aria-label="BMRL"><img src="/assets/bmrl-logo-dark-cutout.png" alt="BMRL"></RouterLink>
      <nav v-if="slides.length" :aria-label="t('personal')">
        <button v-for="(slide, i) of slides" :key="slide" :aria-label="t('slide') + ' ' + (i + 1)"
          :aria-current="i === index ? 'step' : undefined" :class="{ done: i <= index }" @click="jump(i)"></button>
      </nav>
      <RouterLink :to="id ? link(null, wrapped.year) : '/'" class="exit">
        {{ t(id ? 'league' : 'home') }} <ArrowUpRight :size="18" />
      </RouterLink>
    </header>
    <section v-if="!data" class="notice" role="status">
      <h1>{{ t(status) }}</h1>
      <button v-if="status === 'error'" class="cta" @click="load">{{ t('retry') }}</button>
    </section>
    <template v-else-if="id">
      <section class="frame" aria-live="polite" @touchstart.passive="touchstart" @touchend.passive="touchend">
        <Transition name="cut" :css="motion" @before-leave="freeze" :duration="{ enter: duration, leave: Math.round(duration * .28) }">
          <div :key="index" class="reveal" :class="{ cover: !index }" :style="{ '--wipe': duration + 'ms' }">
            <template v-if="!index">
              <h1 class="wordmark">Wrapped <em><Shine :text="String(data.year)" /></em></h1>
              <div class="cover-number"><Shine :text="'#' + formatPilotNumber(data.pilot.number)" /></div>
            </template>
            <Slide v-else :data="data" :kind="slides[index]" :get-card="getCard" />
          </div>
        </Transition>
      </section>
      <footer>
        <div class="identity"><b v-if="index">#{{ formatPilotNumber(data.pilot.number) }}</b>{{ data.pilot.name }}</div>
        <div class="controls">
          <button :disabled="!index" :aria-label="t('prev')" @click="step(-1)"><ArrowLeft /></button>
          <span>{{ String(index + 1).padStart(2, '0') }} <i>/ 0{{ slides.length }}</i></span>
          <button :aria-label="t(last ? 'restart' : 'next')" @click="step(1)"><RotateCcw v-if="last" /><ArrowRight v-else /></button>
        </div>
        <button class="cta" :disabled="saving" @click="save"><Download :size="19" />{{ t(saving ? 'saving' : 'download') }}</button>
        <p v-if="failed" role="alert">{{ t('saveFail') }}</p>
      </footer>
    </template>
    <League v-else :data="data">
      <h1 class="wordmark">Wrapped <em>{{ data.year }}</em></h1>
    </League>
  </main>
</template>

<style scoped>
.wrap {
  --blue: #0340f6;
  --ice: #a4e7ff;
  --night: #030719;
  --tilt: -12deg;
  --dim: #b6c8ef;
  --line: #ffffff30;
  --pad: max(6vw, (100vw - 1450px) / 2);
  --hero: clamp(505px, 44vw, 720px);
  position: relative;
  isolation: isolate;
  min-height: 100dvh;
  background: var(--night);
  color: #fff;
  padding: 0 var(--pad) max(34px, env(safe-area-inset-bottom));
}
.art {
  position: absolute;
  overflow: hidden;
  z-index: -1;
  inset: 0 0 auto;
  height: var(--hero);
  background: radial-gradient(ellipse at 86% 30%, #0340f6 0%, #041e80 26%, transparent 64%);
  mask-image: linear-gradient(black 66%, transparent);
}
.ribbons {
  position: absolute;
  inset: 0 -12% 0 58%;
  transform: skewX(var(--tilt));
  background: linear-gradient(90deg, transparent, #06156c 40%, #030719);
}
.ribbons::before, .ribbons::after, .ribbons i {
  position: absolute; content: ''; inset-block: 0;
}
.ribbons::before {
  left: -18%; width: 130%;
  background: repeating-linear-gradient(90deg, #5b97ff70 0 1px, transparent 1px 9px);
  mask-image: linear-gradient(90deg, transparent, black 35%, transparent 70%);
}
.ribbons i:first-child {
  left: 0; width: 27%;
  background: linear-gradient(180deg, #051052, var(--blue) 52%, #70c4ff 85%, var(--ice));
  border-left: 1px solid #bbedffb0;
}
.ribbons i:nth-child(2) {
  left: 31%; width: 21%;
  background: linear-gradient(#1b57ff, var(--ice) 22%, #2b66ff 39%, var(--blue) 74%, #000b48);
}
.ribbons i:last-child {
  left: 56%; width: 5%;
  background: linear-gradient(#040d4f, var(--blue) 42%, #89d6ff 67%, var(--blue));
}
.ribbons::after {
  left: 65%; width: 30%;
  background: linear-gradient(#03114c, #0340f6 87%);
  border-left: 1px solid #6cbeff;
}
.art::after {
  content: ''; position: absolute; inset: 0;
  background: linear-gradient(var(--night), transparent 25% 80%, var(--night));
}
.story { display: flex; flex-direction: column; min-height: 100svh; }
.story .art { height: 100%; mask-image: none; }
.story { overflow-x: clip; }
/* Inner slides keep the ribbons saturated but below the luminance of the type. */
.inner .ribbons { transform: translateX(var(--shift, 0)) skewX(var(--tilt)); }
.inner .ribbons i:first-child { background: linear-gradient(#030b3c, #0230c4 38%, var(--blue) 72%, #0a2a9c); }
.inner .ribbons i:nth-child(2) { background: linear-gradient(var(--blue), #1c55ff 34%, #0230c4 68%, #020a38); }
.inner .ribbons i:last-child { background: linear-gradient(#0a2a9c, #5b97ff 45%, var(--blue)); }
[data-slide=distance] { --shift: 8vw; }
[data-slide=favorites] { --shift: -24vw; }
[data-slide=best] { --shift: -9vw; }
[data-slide=rival] { --shift: 16vw; }
[data-slide=trend] { --shift: -16vw; }
[data-slide=honours] { --shift: 10vw; }
[data-slide=title] { --shift: 3vw; }
.ribbons b { position: absolute; top: 0; left: 12%; width: 2px; height: 34%; opacity: 0; background: linear-gradient(white, var(--ice) 20%, transparent); }
.ribbons b:nth-of-type(2) { left: 47%; height: 22%; }
.ribbons b:last-child { left: 63%; width: 4px; height: 46%; }
.motion .ribbons b { opacity: .8; transform: translateY(340%); animation: streak 5.5s 1.2s linear infinite backwards; }
.motion .ribbons b:nth-of-type(2) { transform: translateY(500%); animation-duration: 7.5s; animation-delay: 2.6s; }
.motion .ribbons b:last-child { transform: translateY(260%); animation-duration: 9s; animation-delay: 4s; }
@keyframes streak { 45%, to { transform: translateY(-110%); } }
.motion .ribbons { transition: translate .6s ease-out; }
.bar, footer { position: relative; z-index: 1; display: grid; align-items: center; grid-template-columns: 1fr minmax(240px, 36%) 1fr; gap: 20px; }
.bar { padding-block: 28px; }
.bar img { width: 118px; display: block; }
.bar a { width: fit-content; color: inherit; text-decoration: none; }
.exit { grid-column: 3; justify-self: end; display: flex; align-items: center; gap: 8px; font-weight: 600; }
.exit:hover { color: var(--ice); }
nav { display: flex; gap: 5px; }
.wrap button { border: none; color: inherit; background: none; padding: 0; cursor: pointer; font-family: inherit; }
nav button { flex: 1; height: 44px; }
nav button::after { content: ''; display: block; height: 4px; background: #ffffff59; transform: skewX(var(--tilt)); }
nav .done::after { background: var(--ice); }
nav button:hover::after { background: white; }
.notice, .reveal { display: flex; flex-direction: column; justify-content: center; }
.notice, .frame { flex: 1; padding-block: 32px; }
/* Both slides of a transition share one cell and fill it. A leaving slide keeps its
   box, so anything pinned to its edges stays put when the exit animation starts. */
.frame { display: grid; }
.reveal { grid-area: 1 / 1; min-width: 0; position: relative; }
.notice { align-items: start; min-height: 50vh; }
.cover-number {
  position: absolute; right: 0; bottom: 4%; width: fit-content;
  font: 900 min(13vw, 24svh)/1 var(--font-display); transform: skewX(var(--tilt)); letter-spacing: -.04em; --glint: var(--ice);
}
.motion .cover-number { animation: number-in .55s .34s var(--ease-out) backwards; }
@keyframes number-in { from { opacity: 0; transform: skewX(var(--tilt)) translateY(36%); } }
.frame { position: relative; touch-action: pan-y pinch-zoom; min-height: 365px; }
.wordmark {
  margin: 0; width: fit-content; font: 900 clamp(44px, 7.65vw, 130px)/.93 var(--font-display);
  text-transform: uppercase; letter-spacing: -.04em; transform: skewX(var(--tilt)); padding-left: .12em;
}
.wordmark em { display: block; font-size: 1.42em; font-style: normal; color: var(--ice); }
.wordmark em::after {
  content: ''; display: inline-block; width: .84em; height: .42em; margin-left: .14em;
  background: conic-gradient(from 90deg, white 25%, transparent 0 50%, white 0 75%, transparent 0) 0 0 / .21em .21em;
  mask-image: linear-gradient(90deg, black 25%, #0003);
}
footer { padding-top: 24px; border-top: 1px solid var(--line); }
.identity { display: flex; gap: 14px; align-items: center; overflow-wrap: anywhere; min-width: 0; font: 700 clamp(15px,1.45vw,24px)/1.3 var(--font-display); }
.identity b { font: 600 1em var(--font-mono); color: var(--ice); white-space: nowrap; }
.controls { display: flex; justify-content: center; align-items: center; gap: 18px; font: 600 15px var(--font-mono); }
.controls i { font-style: normal; color: var(--dim); }
.controls button, .wrap .cta { display: inline-flex; align-items: center; justify-content: center; border-radius: 40px; height: 54px; }
.controls button { border: 1px solid #ffffff66; width: 54px; }
.controls button:last-child { background: white; color: var(--night); }
.wrap .cta { background: var(--blue); color: white; padding-inline: 24px; gap: 9px; font-size: 16px; font-weight: 750; justify-self: end; }
.wrap button:disabled { opacity: .36; cursor: default; }
.controls button:enabled:hover, .wrap .cta:hover { background: var(--ice); color: var(--night); }
footer p { grid-column: 1/-1; margin: 0; }
.motion .ribbons i {
  inset-block: -14%;
  animation: drift 7s ease-in-out infinite alternate, launch .85s var(--ease-out) backwards;
}
@keyframes drift { from { transform: translateY(-9%); } to { transform: translateY(9%); } }
.motion .ribbons i:nth-child(2) { animation-delay: -5s, .08s; }
.motion .ribbons i:last-child { animation-delay: -2s, .14s; }
@keyframes launch { from { opacity: 0; transform: translateY(80%); } }
.motion .wordmark em { animation: launch .7s .08s var(--ease-out) backwards; }
.motion .cut-leave-active {
  pointer-events: none; align-self: start;
  animation: depart calc(var(--out) * .26) ease-in both;
}
.motion .cut-enter-active > .wordmark { animation: fade .3s .21s backwards; }
@keyframes fade { from { opacity: 0; } }
.motion .cut-enter-active::before {
  position: fixed; content: ''; inset: 0 -50vw; pointer-events: none; z-index: 3;
  /* The sheet is 200vw wide; viewport units keep several stripes on screen at once. */
  background: linear-gradient(90deg,
    white 0 9vw, var(--night) 9vw 12vw, var(--ice) 12vw 28vw, var(--night) 28vw 31vw,
    var(--blue) 31vw 74vw, white 74vw 79vw, var(--night) 79vw 85vw, var(--blue) 85vw 116vw,
    var(--ice) 116vw 130vw, var(--night) 130vw 134vw, #0023a9 134vw, var(--blue) 168vw,
    white 168vw 186vw, var(--ice) 186vw);
  animation: wipe var(--wipe) cubic-bezier(.24,.64,.36,1) both;
}
.backward .cut-enter-active::before { --from: 105%; --to: -105%; }
@keyframes wipe {
  from { transform: translateX(var(--from, -105%)) skewX(var(--tilt)); animation-timing-function: cubic-bezier(.64,0,.7,1); }
  28% { transform: translateX(0) skewX(var(--tilt)); }
  to { transform: translateX(var(--to, 105%)) skewX(var(--tilt)); }
}
@keyframes depart { to { opacity: 0; transform: translate(1.7vh,-8vh); } }

@media (max-width: 900px) {
  .wrap { --pad: 5vw; }
  .bar, footer { grid-template-columns: 1fr auto 1fr; gap: 12px; }
  nav { width: 32vw; }
  .wrap .cta { padding-inline: 16px; font-size: 14px; }
}
@media (max-width: 720px) {
  .wrap { --hero: clamp(390px, 114vw, 615px); padding-bottom: max(20px, env(safe-area-inset-bottom)); }
  .bar { padding: 20px 0 0; gap: 0; }
  .bar img { width: 92px; }
  .bar nav { width: 100%; grid-column: 1/-1; grid-row: 2; }
  .exit { font-size: 14px; }
  .art { background: radial-gradient(ellipse at 95% 47%, #0340f6, #041e8088 34%, transparent 74%); }
  .ribbons { inset: 0 -29% 0 49%; }
  .story .ribbons { inset: 0 -32% 0 46%; }
  .wrap:not(.story) .art::after { background: linear-gradient(var(--night), #03071988 38%, transparent 58%, var(--night)); }
  .inner .art::after { background: linear-gradient(var(--night) 4%, transparent 26% 70%, var(--night) 88%); }
  .story:not(.inner) .art::after { background: linear-gradient(var(--night), transparent 56% 68%, var(--night) 91%); }
  .frame { padding-top: 3svh; min-height: 350px; }
  .reveal.cover { justify-content: flex-start; }
  .wordmark { font-size: 12.6vw; margin-left: 1vw; }
  .story:not(.inner) .frame { padding-top: min(10svh, 20vw); }
  .cover-number {
    position: static; margin: min(14svh, 27vw) auto 0; font-size: min(25vw, 16svh);
  }
  footer { grid-template-columns: 1fr 1fr; padding-top: 16px; gap: 16px 8px; }
  .identity { grid-column: 1/-1; font-size: 18px; }
  .controls { gap: 8px; font-size: 12px; justify-content: start; white-space: nowrap; }
  .controls button { width: 44px; }
  .controls button, .wrap .cta { height: 44px; }
  .wrap .cta { font-size: 13px; padding-inline: 12px; gap: 6px; white-space: nowrap; }
}
@media (max-width: 370px) {
  .controls span { display: none; }
  .wrap .cta { padding-inline: 10px; }
}
@media (max-width: 720px) and (max-height: 660px) {
  .frame { min-height: 288px; padding-block: 6px; }
  .bar { padding-top: 12px; }
  .story:not(.inner) .frame { padding-top: 5svh; }
  .cover-number { margin-top: 10svh; }
  footer { padding-top: 12px; gap: 12px 8px; }
  .identity { font-size: 16px; }
}
</style>
