<script setup>
// Home hero: the league's four numbers over the racing lines. The page opens
// straight on them, without a headline.
import { defineAsyncComponent } from 'vue'
import { useI18n } from 'vue-i18n'
import CountUp from '../../ui/fx/CountUp.vue'
import RacingLines from '../../ui/fx/RacingLines.vue'
import { season } from '../../winter/season'

// In winter the racing lines become Christmas lights (loaded only then).
const WinterGarland = defineAsyncComponent(() => import('../../winter/WinterGarland.vue'))

defineProps({
  stats: { type: Object, required: true }
})

const { t } = useI18n()
</script>

<template>
  <section class="hero" aria-labelledby="home-hero-title">
    <!-- In winter the lines themselves become the garland's wires. -->
    <WinterGarland v-if="season.winter" class="hero__lines" />
    <RacingLines v-else class="hero__lines" />
    <div class="hero__grid ui-shell ui-shell--wide">
      <!-- The page's heading, for screen readers and search only: nothing is written above the numbers. -->
      <h1 id="home-hero-title" class="visually-hidden">{{ t('home.hero.label') }}</h1>
      <dl class="hero__stats">
        <div v-reveal="{ delay: 120, y: 12 }" class="hero__stat">
          <dt>{{ t('home.stats.pilots') }}</dt>
          <dd><CountUp :value="stats.pilots" /></dd>
        </div>
        <div v-reveal="{ delay: 200, y: 12 }" class="hero__stat">
          <dt>{{ t('home.stats.completed') }}</dt>
          <dd><CountUp :value="stats.completed_races" /></dd>
        </div>
        <div v-reveal="{ delay: 280, y: 12 }" class="hero__stat hero__stat--live">
          <dt><span class="ui-dot ui-dot--green ui-dot--live"></span>{{ t('home.stats.open') }}</dt>
          <dd><CountUp :value="stats.open_races" /></dd>
        </div>
        <div v-reveal="{ delay: 360, y: 12 }" class="hero__stat">
          <dt>{{ t('home.stats.staff') }}</dt>
          <dd><CountUp :value="stats.staff" /></dd>
        </div>
      </dl>
    </div>
  </section>
</template>

<style scoped>
.hero {
  position: relative;
  padding: clamp(14px, 2.4vw, 28px) 0 clamp(18px, 3vw, 28px);
  overflow: hidden;
}

.hero__lines {
  opacity: 0.9;
  -webkit-mask-image: linear-gradient(90deg, transparent, #000 25%, #000 75%, transparent);
  mask-image: linear-gradient(90deg, transparent, #000 25%, #000 75%, transparent);
}

/* The garland's bulbs hang lower than the lines did: fade them out towards
   the bottom too, instead of cutting them at the hero's edge. */
:root[data-season='winter'] .hero__lines {
  opacity: 1;
  -webkit-mask-image: linear-gradient(90deg, transparent, #000 22%, #000 78%, transparent), linear-gradient(180deg, #000 72%, transparent 100%);
  -webkit-mask-composite: source-in;
  mask-image: linear-gradient(90deg, transparent, #000 22%, #000 78%, transparent), linear-gradient(180deg, #000 72%, transparent 100%);
  mask-composite: intersect;
}

.hero__grid {
  position: relative;
}

.hero__stats {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  margin: 0;
  border-top: 1px solid var(--c-line);
}

.hero__stat {
  display: grid;
  gap: 6px;
  padding: 16px 20px 4px 0;
}

.hero__stat + .hero__stat {
  padding-left: 20px;
  border-left: 1px solid var(--c-line);
}

.hero__stat dt {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  color: var(--c-text-3);
  font-family: var(--font-mono);
  font-size: 11px;
  font-weight: 600;
  letter-spacing: 0.14em;
  text-transform: uppercase;
}

/* The garland's wires and bulbs run right through the small labels: each one
   sits on a frosted chip of the page colour, so it reads over them. */
:root[data-season='winter'] .hero__stat dt {
  width: max-content;
  max-width: 100%;
  margin-left: -6px;
  padding: 3px 6px;
  border-radius: 6px;
  background: color-mix(in srgb, var(--c-bg) 86%, transparent);
  -webkit-backdrop-filter: blur(3px);
  backdrop-filter: blur(3px);
}

.hero__stat dd {
  margin: 0;
  color: var(--c-text);
  font-size: clamp(26px, 3vw, 38px);
  font-weight: 600;
}

@media (max-width: 680px) {
  .hero__stats {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .hero__stat:nth-child(3) {
    padding-left: 0;
    border-left: 0;
  }

  .hero__stat:nth-child(n + 3) {
    border-top: 1px solid var(--c-line);
  }
}
</style>
