<script setup>
import { computed } from 'vue'
import { useI18n } from 'vue-i18n'
import messages from '../copy'
import Counter from '../Counter.vue'
import Results from '../League.vue'
import { scenes } from './looks'
import Logo from './Logo.vue'
import Screen from './Screen.vue'

const props = defineProps({ data: { type: Object, required: true }, look: { type: String, required: true }, arrived: { type: Boolean, default: false } })
const { t } = useI18n({ messages })
const scene = computed(() => scenes(props.look, ['league'])[0])
const totals = computed(() => ({ races: props.data.races, pilots: props.data.pilots.length, laps: props.data.laps }))
</script>

<template>
  <div class="hero" :class="{ arrived }">
    <Screen :scene="scene">
      <template #default="{ logo }">
        <div class="cover">
          <div class="top">
            <RouterLink to="/" class="logo"><Logo :kind="logo" /></RouterLink>
            <RouterLink to="/" class="out">{{ t('home') }}</RouterLink>
          </div>
          <h1>Wrapped<br>{{ data.year }}</h1>
          <dl>
            <div v-for="(n, label, i) in totals" :key="label"><dt>{{ t(label) }}</dt><dd><Counter :value="n" :order="i" /></dd></div>
          </dl>
        </div>
      </template>
    </Screen>
  </div>
  <div class="sheet" :class="{ rise: arrived }"><Results :data="data" bare /></div>
</template>

<style scoped>
.hero { position: relative; height: clamp(520px, 82svh, 900px); overflow: hidden; container-type: size; --late: .1s; }
.cover { height: 100%; display: flex; flex-direction: column; justify-content: space-between; padding: 5cqh 5cqw; font: 500 clamp(15px, 1.05cqw, 21px)/1.3 var(--font-body); }
.top { display: flex; justify-content: space-between; align-items: center; height: 44px; }
.logo { width: clamp(96px, 7.7cqw, 148px); }
a { color: inherit; text-decoration: none; font-weight: 600; }
.out:hover { text-decoration: underline; text-underline-offset: 6px; }
h1 { margin: 0; font: 900 min(12cqw, 27cqh)/.98 var(--font-display); letter-spacing: -.03em; text-transform: none; }
dl { display: flex; gap: 5cqw; margin: 0; }
dt { margin-bottom: 4px; }
dd { margin: 0; font: 700 clamp(24px, 3cqw, 58px)/1.05 var(--font-display); letter-spacing: -.02em; }
/* The tables sit on white paper in both looks and reuse the shared component. */
.sheet {
  --ink: #030719; --ice: #0340f6; --dim: #4a5573; --line: #03071926; --field: #fff;
  background: white; color: var(--ink); color-scheme: light; --scheme: light; font: 500 16px/1.4 var(--font-body);
  padding: 2vw 5vw 60px;
}
/* After the band the screen is one colour, so the paper comes up from its lower edge. */
.motion .arrived :is(h1, dl) { animation: along .6s cubic-bezier(.16,.8,.24,1) backwards; }
.motion .arrived dl { animation-delay: .12s; }
@keyframes along { from { opacity: 0; transform: translate(-3.7cqh, 8cqh); } }
.motion .rise { animation: rise .7s .05s cubic-bezier(.16,.8,.24,1) backwards; }
@keyframes rise { from { transform: translateY(max(18svh, 100svh - 900px)); } }
@container (max-width: 720px) {
  h1 { font-size: min(15cqw, 24cqh); white-space: nowrap; }
  .cover { padding-block: 2.2cqh 4cqh; }
}
</style>
