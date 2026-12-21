<script setup>
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { ArrowLeft } from 'lucide-vue-next'
import { formatPilotNumber } from '../../../pilotDisplay'
import messages from '../copy'
import { link } from '../release'
import { useWrapped } from '../useWrapped'
import Logo from './Logo.vue'
import Slide from './Slide.vue'

const props = defineProps({
  kind: { type: String, required: true },
  look: { type: String, required: true },
  logo: { type: String, required: true },
  getCard: { type: Function, required: true }
})
const { t } = useI18n({ messages })
const wrapped = useWrapped()
// A leaving page keeps its own place in the story while the next one slides in.
const place = wrapped.slides.indexOf(props.kind)
const last = place === wrapped.slides.length - 1
const number = computed(() => formatPilotNumber(wrapped.data.pilot.number))
</script>

<template>
  <div class="leaf" :class="kind">
    <header>
      <RouterLink to="/" class="logo"><Logo :kind="logo" /></RouterLink>
      <span class="edition">Wrapped {{ wrapped.data.year }}</span>
      <nav :aria-label="t('personal')">
        <button v-for="(slide, i) of wrapped.slides" :key="slide" :aria-label="t('slide') + ' ' + (i + 1)"
          :aria-current="i === place ? 'step' : undefined" :class="{ done: i <= place }" @click="wrapped.jump(i)"></button>
      </nav>
      <RouterLink :to="link(null, wrapped.year)" class="out">{{ t('league') }}</RouterLink>
    </header>
    <div class="body"><Slide :kind="kind" :look="look" :get-card="getCard" /></div>
    <footer>
      <p class="who">
        <template v-if="place || look === 'slash'">{{ wrapped.data.pilot.name }}</template>
        <span v-if="place || look === 'white'">№ {{ number }}</span>
      </p>
      <div class="acts">
        <button class="save" data-action="save" :disabled="wrapped.saving" @click="wrapped.save(getCard)">{{ t(wrapped.saving ? 'saving' : 'download') }}</button>
        <button v-if="place" class="back" data-action="back" :aria-label="t('prev')" @click="wrapped.step(-1)"><ArrowLeft :size="22" /></button>
        <button class="go" data-action="go" @click="wrapped.step(1)">{{ t(last ? 'restart' : place ? 'next' : 'open') }}</button>
      </div>
      <p v-if="wrapped.failed" class="fail" role="alert">{{ t('saveFail') }}</p>
    </footer>
  </div>
</template>

<style scoped>
/* Not `.page`: the site's own class of that name caps the width at 1760px. */
.leaf { height: 100%; display: grid; grid-template: auto minmax(0, 1fr) auto / minmax(0, 1fr); padding: 5cqh 5cqw; font: 500 clamp(15px, 1.05cqw, 21px)/1.3 var(--font-body); }
header { display: flex; align-items: center; gap: 3cqw; height: 44px; }
a { color: inherit; text-decoration: none; }
.logo { width: clamp(96px, 7.7cqw, 148px); }
nav { display: flex; margin-left: auto; }
button { font: 600 1em/1 var(--font-body); color: inherit; background: none; border: 0; padding: 0; cursor: pointer; }
/* Progress reads as a row of the league's slashes. */
nav button { width: 26px; height: 44px; display: grid; place-items: center; }
nav button::after { content: ''; width: 9px; height: 18px; transform: skewX(-25deg); background: currentColor; opacity: .3; transition: opacity .2s; }
nav button:is(.done, :hover)::after { opacity: 1; }
.out, .save { font-weight: 600; }
.out, .acts button { white-space: nowrap; }
.body { min-height: 0; min-width: 0; display: grid; align-items: center; }
footer { display: flex; align-items: center; justify-content: space-between; gap: 2cqw; min-height: 60px; position: relative; }
p { margin: 0; }
.who { display: flex; flex-wrap: wrap; align-items: baseline; gap: 4px 20px; min-width: 0; font: 700 clamp(17px, 1.5cqw, 28px)/1.15 var(--font-display); letter-spacing: -.02em; }
.slash .cover .who { font-size: clamp(22px, 2.4cqw, 46px); }
.who span { font: 500 clamp(15px, 1.05cqw, 21px) var(--font-body); letter-spacing: 0; }
.acts { display: flex; align-items: center; gap: 28px; flex-shrink: 0; }
.save, .back { height: 60px; }
.save:hover, .out:hover { text-decoration: underline; text-underline-offset: 6px; }
.back { width: 44px; display: grid; place-items: center; }
.go { height: 60px; padding: 0 46px; background: var(--fg); color: var(--bg); clip-path: polygon(28px 0, 100% 0, calc(100% - 28px) 100%, 0 100%); transition: transform .16s var(--ease-out); }
.go:active { transform: scale(.97); }
button:disabled { opacity: .5; cursor: default; }
button:focus-visible, a:focus-visible { outline: 2px solid currentColor; outline-offset: 4px; }
/* The shape clips an outer outline, so the ring goes inside. */
.go:focus-visible { outline-color: var(--bg); outline-offset: -8px; }
.fail { position: absolute; right: 0; bottom: 100%; padding-bottom: 8px; }
/* The white look keeps its actions on the paper side, clear of the stripes. */
@container (min-width: 720.02px) {
  .white footer { flex-direction: row-reverse; justify-content: flex-end; gap: 4cqw; }
  .white .acts { flex-direction: row-reverse; }
  .white .fail { right: auto; left: 0; }
}
@container (max-width: 720px) {
  .leaf { padding: 2.2cqh 5cqw 2.6cqh; }
  header { gap: 8px; }
  .edition { display: none; }
  .logo { width: 88px; }
  /* Eight slides are wider than a 360px phone allows, so the marks move closer. */
  nav { margin-inline: auto; min-width: 0; }
  header > a { flex: none; }
  nav button { width: 20px; }
  nav button::after { width: 7px; height: 15px; }
  .out { font-size: 14px; }
  footer { flex-direction: column; align-items: stretch; gap: 10px; }
  .acts { gap: 12px; }
  .save { margin-right: auto; }
  .save, .back, .go { height: 52px; }
  .go { padding: 0 34px; clip-path: polygon(24px 0, 100% 0, calc(100% - 24px) 100%, 0 100%); }
}
</style>
