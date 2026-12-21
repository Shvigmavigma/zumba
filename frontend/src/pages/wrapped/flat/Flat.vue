<script setup>
import { computed, nextTick, onMounted, onUnmounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { onBeforeRouteLeave, onBeforeRouteUpdate, useRouter } from 'vue-router'
import messages from '../copy'
import { motion } from '../motion'
import { usePauseWhenHidden } from '../ambient'
import { cardCache, prepare, useWrapped } from '../useWrapped'
import { createCard } from './card'
import { cover, covered, drop, open } from './curtain'
import { BLUE, WHITE, between, scenes } from './looks'
import League from './League.vue'
import Story from './Story.vue'
import { useSweep } from './sweep'

const props = defineProps({ look: { type: String, required: true } })
const { t, locale } = useI18n({ messages })
const wrapped = useWrapped()
const root = ref(null)
const getCard = cardCache(() => createCard(props.look, wrapped.data, t, locale.value))
const story = computed(() => scenes(props.look, wrapped.slides))
const { panes, kept, moving, rushed } = useSweep(root, () => wrapped.index, motion, () => wrapped.data ? wrapped.slides.length : 0)
const below = i => panes.value[panes.value.indexOf(i) - 1]
usePauseWhenHidden()

// The poster of the last slide is drawn while the slide before it rests, not during the move.
watch(() => wrapped.index, (index, _, cleanup) => {
  if (index !== wrapped.slides.length - 2) return
  const timer = setTimeout(() => getCard().catch(() => {}), 1600)
  cleanup(() => clearTimeout(timer))
})

// Between the league and a pilot the same band covers the change of the route.
const fill = props.look === 'white' ? WHITE : BLUE
const arrived = covered()
const early = ref(arrived ? 0 : -1)
watch(panes, () => { if (!panes.value.includes(early.value)) early.value = -1 })
const router = useRouter()
let target
let away = false
function close(to, side) {
  target = to
  const ground = wrapped.id ? story.value[wrapped.index]?.ground.bg : scrollY > innerHeight / 3 ? WHITE : fill
  return cover({
    side, fill, lead: props.look === 'white' ? '34cqw' : '16cqw',
    band: props.look === 'white' ? 'linear-gradient(90deg, #0340f6 46%, white 46% 60%, #030719 60%)' : between(ground, fill)
  })
}
onBeforeRouteUpdate(async (to, from) => {
  if (to.path === from.path || !motion.value) return
  away = false
  prepare(to.params.year, to.params.id)
  await close(to, to.params.id ? 1 : -1)
})
// Back to the site: the same band closes the recap and moves on over the new page.
onBeforeRouteLeave(async to => {
  if (!motion.value) return drop()
  away = true
  await close(to, -1)
})
onUnmounted(() => { if (away) open(props.look === 'white' ? undefined : WHITE, true) })
// The visitor stays after all, and no later click is on its way.
const stops = [router.afterEach((to, _, failure) => { if (failure && to === target) drop() }), router.onError((_, to) => { if (to === target) drop() })]
onUnmounted(() => stops.forEach(stop => stop()))
if (arrived) {
  const reveal = () => open(props.look === 'white' ? undefined : between(fill, WHITE))
  // A slow connection gets the usual loading message instead of an empty screen.
  const slow = setTimeout(reveal, 1200)
  onMounted(() => watch(() => wrapped.status !== 'loading' || wrapped.data, ready => ready && reveal(), { immediate: true, flush: 'post' }))
  onUnmounted(() => clearTimeout(slow))
}

// The controls belong to the slide that leaves. Hand the focus to their successors.
watch(() => wrapped.index, () => {
  const action = root.value?.contains(document.activeElement) && document.activeElement.dataset.action
  if (action) nextTick(() => root.value?.querySelector(`.pane[data-slide="${wrapped.index}"] .plate > .layer [data-action="${action}"]:enabled`)?.focus({ preventScroll: true }))
})
</script>

<template>
  <main ref="root" class="flat" :class="[look, { motion }]">
    <section v-if="!wrapped.data" class="notice" role="status">
      <h1>{{ t(wrapped.status) }}</h1>
      <button v-if="wrapped.status === 'error'" @click="wrapped.load">{{ t('retry') }}</button>
      <RouterLink v-if="wrapped.status === 'missing'" to="/">{{ t('home') }}</RouterLink>
    </section>
    <League v-else-if="!wrapped.id" :data="wrapped.data" :look="look" :arrived="arrived" />
    <div v-else class="stage" @touchstart.passive="wrapped.touchstart" @touchend.passive="wrapped.touchend">
      <div v-for="i in kept" v-show="panes.includes(i)" :key="i" class="pane" :class="{ moving: moving.includes(i), rushed: rushed.includes(i), early: i === early }" :data-slide="i" :inert="i !== wrapped.index">
        <div class="sweep">
          <i class="lead" aria-hidden="true" :style="look === 'slash' && below(i) >= 0 ? { background: between(story[below(i)].ground.bg, story[i].ground.bg) } : undefined"></i>
          <div class="window"><div class="plate">
            <Story :scene="story[i]" :kind="wrapped.slides[i]" :look="look" :get-card="getCard" :shown="panes.includes(i)" />
          </div></div>
        </div>
      </div>
    </div>
  </main>
</template>

<style scoped>
.flat { --blue: #0340f6; --night: #030719; min-height: 100svh; background: white; color: var(--night); overflow-x: clip; }
.flat.slash { background: var(--blue); color: white; }
.notice { min-height: 100svh; padding: 8vw; display: flex; flex-direction: column; justify-content: center; align-items: start; gap: 24px; }
.notice h1 { margin: 0; font: 700 clamp(24px, 4vw, 56px)/1.1 var(--font-display); }
.notice button, .notice a { font: 600 17px var(--font-body); color: inherit; background: none; border: 0; padding: 12px 0; text-decoration: underline; text-underline-offset: 6px; cursor: pointer; }
.stage { position: relative; height: max(100svh, 560px); overflow: hidden; container-type: size; touch-action: pan-y pinch-zoom; }
/* The path includes the lead, so at its far end nothing of it is left on the screen. */
.pane { --late: .34s; --lead: 16cqw; --travel: calc(100cqw + 46.8cqh + var(--lead)); position: absolute; inset: 0; isolation: isolate; }
.pane.early { --late: 0s; }
.white .pane { --lead: 34cqw; }
.pane[inert] { pointer-events: none; }
/* Half the height times tan 25°: how far a skewed edge leans past the screen. */
.sweep { --lean: 23.4cqh; position: absolute; inset: 0 calc(var(--lean) * -1); }
.window { position: absolute; inset: 0; }
.plate { position: absolute; inset: 0; }
/* With several slides on the move Firefox draws an animated stripe a frame behind its slide.
   So when slides are flicked through, they come with the stripe in place, and it sways at rest. */
.rushed :deep(.cut), .rushed :deep(.cut > .layer) { animation-duration: 0s, 4.5s; animation-delay: 0s, 1.6s; }
.moving .window { overflow: hidden; }
.moving :is(.sweep, .plate) { will-change: transform; }
.plate > :deep(.layer) { inset-inline: var(--lean); }
.plate > :deep(.cut) { margin-left: var(--lean); }
.lead { position: absolute; inset-block: 0; right: 100%; width: var(--lead); background: white; visibility: hidden; }
.moving .lead { visibility: visible; }
.white .lead { background: linear-gradient(90deg, var(--blue) 46%, white 46% 60%, var(--night) 60%); }
</style>
