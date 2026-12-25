<script setup>
// The season recap on the home page, in the look of the recap itself: a pilot
// with a story opens their own, everybody else the league's.
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import { formatPilotNumber } from '../../pilotDisplay'
import { state } from '../../store'
import WrappedLink from '../wrapped/WrappedLink.vue'
import { YEAR, hasStory } from '../wrapped/release'

const { t } = useI18n()
const id = computed(() => hasStory(state.user?.id) ? state.user.id : null)
const figure = computed(() => id.value ? formatPilotNumber(state.user.pilot_number) : String(YEAR))
const title = computed(() => id.value ? t('home.wrapped.yours', { year: YEAR }) : 'BMRL Wrapped')
</script>

<template>
  <WrappedLink :id="id" class="plate" :class="{ year: !id }" :aria-label="title + '. ' + t(id ? 'home.wrapped.story' : 'home.wrapped.league')">
    <!-- The stripe repaints what it crosses: the second face is the same content in its colours. -->
    <span v-for="face in ['ground', 'cut']" :key="face" :class="face" aria-hidden="true">
      <span class="face">
        <b>{{ figure }}</b>
        <span class="text"><strong>{{ title }}</strong><span>{{ t(id ? 'home.wrapped.story' : 'home.wrapped.league') }}</span></span>
        <span class="go">{{ t('home.wrapped.open') }}</span>
      </span>
    </span>
  </WrappedLink>
</template>

<style scoped>
.plate {
  --at: 14cqw; --wide: 9cqw;
  position: relative; display: block; height: clamp(150px, 12vw, 190px); overflow: hidden; container-type: size;
  border-radius: var(--r-xl); text-decoration: none; isolation: isolate;
}
.plate.year { --at: 18cqw; }
/* On a light page the electric blue vibrates against the pale ground; a
   deeper blue of the same hue and a short shadow seat the plate. */
:root[data-theme='light'] .plate { box-shadow: var(--shadow-1); }
:root[data-theme='light'] .ground { --bg: #1a3fc4; }
:root[data-theme='light'] .cut { --fg: #1a3fc4; }
.ground, .cut { position: absolute; inset: 0; background: var(--bg); color: var(--fg); }
.ground { --bg: #0340f6; --fg: white; }
.cut {
  --bg: white; --fg: #0340f6;
  inset-inline: auto; left: var(--at); width: var(--wide); overflow: hidden;
  transform: translateX(var(--shift, 0px)) skewX(-25deg); transition: transform .7s cubic-bezier(.2,.75,.2,1);
}
.face {
  position: absolute; inset: 0; box-sizing: border-box; width: 100cqw; padding: 0 clamp(20px, 3cqw, 44px);
  display: flex; align-items: center; gap: clamp(20px, 4cqw, 64px); white-space: nowrap;
}
/* The copy moves against its window, so only the edge of the stripe travels. */
.cut .face {
  left: calc(var(--at) * -1); transform-origin: calc(var(--at) + var(--wide) / 2) 50%;
  transform: skewX(25deg) translateX(calc(var(--shift, 0px) * -1)); transition: inherit;
}
b { font: 900 80cqh/1 var(--font-display); letter-spacing: -.03em; font-variant-numeric: tabular-nums; }
.text { display: grid; gap: 6px; font: 500 clamp(15px, 1.2cqw, 18px)/1.3 var(--font-body); }
strong { font: 700 clamp(20px, 2.3cqw, 34px)/1.1 var(--font-display); letter-spacing: -.02em; }
.go {
  position: relative; isolation: isolate; margin: 0 12px 0 auto; padding: 18px 34px; color: var(--bg); font: 600 16px/1 var(--font-body);
}
.go::before { content: ''; position: absolute; inset: 0; z-index: -1; background: var(--fg); transform: skewX(-25deg); }
.plate:focus-visible { outline: 2px solid var(--c-text); outline-offset: 3px; }
@media (hover: hover) { .plate:hover { --shift: 2cqw; } }
@media (prefers-reduced-motion: no-preference) {
  .cut { animation: in 1s .15s cubic-bezier(.2,.75,.2,1) backwards; }
  .cut .face { animation: out 1s .15s cubic-bezier(.2,.75,.2,1) backwards; }
}
@media (prefers-reduced-motion: reduce) { .cut { transition: none; } }
/* `translate`, not `transform`: the hover transition owns that one, and starting it
   mid-entrance froze the stripe halfway and then snapped it into place. */
@keyframes in { from { translate: 90cqw; } }
@keyframes out { from { translate: -90cqw; } }
@container (max-width: 860px) { .go { display: none; } }
@container (max-width: 620px) {
  .face { flex-direction: column; align-items: start; justify-content: center; gap: 10px; }
  b { font-size: 46cqh; }
}
@media (max-width: 900px) { .plate, .plate.year { --at: 20cqw; --wide: 13cqw; } }
/* On a phone the copy stacks under the figure and the stripe stands right of
   it, so no word is cut: the league's plate ("BMRL Wrapped", needs 233px)
   still has the year's last digit crossed, as the figure alone is on wide
   screens; a pilot's own plate has longer copy ("Личные итоги в BMRL
   Wrapped", needs 279px) and the stripe passes beside it. In px: the copy and
   the figure are sized by the plate's fixed height, not its width. */
@media (max-width: 680px) {
  .plate { --at: 286px; --wide: 26cqw; height: 178px; }
  .plate.year { --at: 246px; }
}
</style>
