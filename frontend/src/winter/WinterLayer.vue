<script setup>
// Everything winter that belongs to the whole site rather than to one
// component: the snowfall (unless the visitor stopped it), the snow lying on
// the cards, and a few touches in plain CSS below. Loaded as its own chunk,
// only while winter mode is on (see App.vue).
import { season } from './season'
import WinterSnowCaps from './WinterSnowCaps.vue'
import WinterSnowfall from './WinterSnowfall.vue'
</script>

<template>
  <WinterSnowfall v-if="season.snowfall" />
  <WinterSnowCaps />
</template>

<style>
/* Progress bars become candy canes: red and white twisted stripes with a
   faint glow. Everything here hangs off data-season, so it is inert once
   winter is switched off even though the stylesheet stays loaded. */
:root[data-season='winter'] .ui-meter > span {
  background:
    linear-gradient(180deg, rgba(255, 255, 255, 0.35), transparent 55%),
    repeating-linear-gradient(-55deg, #e3243b 0 5px, #fdf6f6 5px 10px);
  box-shadow: 0 0 12px rgba(227, 36, 59, 0.45);
}

:root[data-season='winter'][data-theme='light'] .ui-meter > span {
  box-shadow: 0 0 0 1px rgba(227, 36, 59, 0.25), 0 2px 8px rgba(227, 36, 59, 0.25);
}

/* New Year palette: the candy cane gets its thin pine-green stripe. */
:root[data-season='winter'][data-palette='xmas'] .ui-meter > span {
  background:
    linear-gradient(180deg, rgba(255, 255, 255, 0.35), transparent 55%),
    repeating-linear-gradient(-55deg, #e3243b 0 5px, #fdf6f6 5px 7.5px, #1f8a5b 7.5px 9.5px, #fdf6f6 9.5px 12px);
}

/* Room above the footer for the fir wood standing on it (WinterTreeline). */
:root[data-season='winter'] .foot {
  padding-top: 116px;
}

@media (max-width: 519px) {
  :root[data-season='winter'] .foot {
    padding-top: 84px;
  }
}
</style>
