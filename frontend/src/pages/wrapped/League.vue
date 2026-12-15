<script setup>
import { computed, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRouter } from 'vue-router'
import { ArrowUpRight, Search, ChevronDown, Users, Flag } from 'lucide-vue-next'
import { formatPilotNumber } from '../../pilotDisplay'
import Counter from './Counter.vue'
import messages from './copy'
import { link } from './release'

const props = defineProps({ data: { type: Object, required: true }, bare: { type: Boolean, default: false } })
const { t } = useI18n({ messages })
const router = useRouter()
// Kept in the history entry, next to the scroll position of the router: Back
// returns to the same list, and a new visit starts with a short one.
const kept = history.state?.league
const search = ref(kept?.search ?? '')
const expanded = ref(kept?.expanded ?? false)
watch([search, expanded], () => history.replaceState({ ...history.state, league: { search: search.value, expanded: expanded.value } }, ''))
const query = computed(() => search.value.trim().toLowerCase())
const ranks = computed(() => new Map(props.data.pilots.map((p, index) => [p.id, index + 1])))
const results = computed(() => {
  const pilots = props.data.pilots
  if (!query.value) return expanded.value ? pilots : pilots.slice(0, 5)
  return pilots.filter(p => p.name.toLowerCase().includes(query.value)
    || ('#' + formatPilotNumber(p.number)).includes(query.value)
    || '#' + p.number === query.value)
})
function openResult() {
  if (query.value && results.value.length) router.push(link(results.value[0].id, props.data.year))
}
</script>

<template>
  <div v-if="!bare" class="intro">
    <slot />
    <dl>
      <div v-for="(n, label, i) in { races: data.races, pilots: data.pilots.length, laps: data.laps }" :key="label">
        <dt>{{ t(label) }}</dt><dd><Counter :value="n" :order="i" /></dd>
      </div>
    </dl>
  </div>
  <div class="league">
    <section>
      <h2>{{ t('leaders') }}</h2>
      <label class="find">
        <Search :size="20" />
        <input v-model="search" type="search" :placeholder="t('search')" :aria-label="t('search')" @keydown.enter="openResult">
      </label>
      <div class="row heading">
        <span>#</span><span>{{ t('pilot') }}</span><span>{{ t('wins') }}</span><span>{{ t('podiums') }}</span><span>{{ t('starts') }}</span>
      </div>
      <p v-if="!results.length" role="status">{{ t('empty') }}</p>
      <RouterLink v-for="p in results" :key="p.id" :to="link(p.id, data.year)" class="row">
        <span>{{ ranks.get(p.id) }}</span>
        <strong>{{ p.name }} <small>#{{ formatPilotNumber(p.number) }}</small></strong>
        <b>{{ p.wins }}</b><span>{{ p.podiums }}</span><span>{{ p.races }}</span><ArrowUpRight :size="18" />
      </RouterLink>
      <button v-if="!query && data.pilots.length > 5" :aria-expanded="expanded" @click="expanded = !expanded">
        {{ t(expanded ? 'fewer' : 'all') }} <ChevronDown :size="16" />
      </button>
    </section>
    <aside>
      <h2>{{ t('records') }}</h2>
      <div v-if="data.largest" class="record">
        <Users /><div>{{ t('largest') }}<strong>{{ data.largest.race.name }}</strong>{{ data.largest.race.track }}</div>
        <b>{{ data.largest.count }} <small>{{ t('pilots') }}</small></b>
      </div>
      <div v-if="data.track" class="record">
        <Flag /><div>{{ t('popular') }}<strong>{{ data.track.name }}</strong></div>
        <b>{{ data.track.count }} <small>{{ t('races') }}</small></b>
      </div>
      <h3 v-if="data.close.length">{{ t('close') }}</h3>
      <div v-for="(pair, i) of data.close" :key="i" class="pair">
        <div>
          <RouterLink :to="link(pair.first.id, data.year)">{{ pair.first.name }}</RouterLink> ·
          <RouterLink :to="link(pair.second.id, data.year)">{{ pair.second.name }}</RouterLink>
          <small>{{ pair.race.track }}</small>
        </div>
        <b>{{ (pair.gap / 1000).toFixed(3) }} {{ t('seconds') }}</b>
      </div>
    </aside>
  </div>
  <details>
    <summary>{{ t('rules') }}</summary>
    <p>{{ t('method') }}</p>
    <p>{{ t('titlesMethod') }}</p>
  </details>
</template>

<style scoped>
.intro { display: flex; flex-direction: column; justify-content: center; gap: clamp(36px,4vw,70px); height: calc(var(--hero) - 100px); }
dl { display: flex; gap: clamp(24px, 4vw, 72px); margin: 0; }
dl div { display: flex; flex-direction: column-reverse; gap: 4px; }
dt, .heading, small { color: var(--dim); font-size: 13px; font-weight: 500; }
dd { font: 700 clamp(24px,2.4vw,40px) var(--font-display); margin: 0; }
.league { display: grid; grid-template-columns: minmax(0, 1.4fr) minmax(0, 1fr); gap: 7vw; padding-top: 40px; }
h2, h3 { margin: 0 0 24px; font: 700 clamp(19px, 2vw, 32px)/1.2 var(--font-display); letter-spacing: -.025em; }
h3 { margin: 32px 0 8px; font-size: 18px; }
.find { display: flex; align-items: center; gap: 12px; background: var(--field, #0b1329); border: 1px solid var(--line); padding-inline: 16px; border-radius: 10px; color: var(--dim); }
.find:focus-within { border-color: var(--ice); }
.find input { color-scheme: var(--scheme, dark); font: 500 16px var(--font-body); background: none; color: var(--ink, white); border: none; outline: none; height: 52px; width: 100%; padding: 0; min-width: 0; }
.find input::placeholder { color: var(--dim); }
.row { display: grid; grid-template-columns: 30px 1fr 13% 14% 12% 18px; gap: 8px; padding-block: 17px; align-items: center; font-variant-numeric: tabular-nums; }
.row, .record, .pair { border-bottom: 1px solid var(--line); }
.row > :nth-child(n+3) { text-align: center; }
.row > :first-child, .row svg { color: var(--dim); }
a { color: var(--ink, white); text-decoration: none; }
a:hover, a:hover svg, button, b { color: var(--ice); }
strong, .pair div { overflow-wrap: anywhere; }
strong small { margin-left: 4px; font-family: var(--font-mono); }
button { margin: 16px 0; padding: 8px 0; border: none; background: none; display: flex; align-items: center; gap: 8px; font: 600 15px var(--font-body); cursor: pointer; }
button[aria-expanded=true] svg { transform: rotate(180deg); }
.record, .pair { display: flex; gap: 16px; align-items: center; padding: 14px 0; color: var(--dim); }
.record svg { color: var(--ice); flex-shrink: 0; }
.record strong { display: block; color: var(--ink, white); font-size: 18px; margin-block: 3px; }
.record b, .pair b { margin-left: auto; font: 700 22px var(--font-mono); text-align: right; white-space: nowrap; }
.record small, .pair small { display: block; font-family: var(--font-body); }
.pair b { font-size: 15px; }
details { max-width: 68ch; margin-top: 32px; color: var(--dim); }
summary { color: var(--ink, white); cursor: pointer; margin-bottom: 12px; }
@media (max-width: 960px) { .league { grid-template-columns: 1fr; } }
@media (max-width: 720px) {
  .intro { padding-top: 40px; justify-content: space-between; height: clamp(330px, 94vw, 520px); }
  dl { gap: 0; justify-content: space-between; }
  dd { font-size: clamp(22px,6.6vw,34px); }
  .league { padding-top: 32px; }
  .heading { font-size: 11px; }
  .row { grid-template-columns: 22px 1fr 48px 56px 18px; gap: 5px; }
  .row > :nth-child(5) { display: none; }
  .row small { display: block; margin-left: 0; }
  .record { font-size: 14px; }
}
</style>
