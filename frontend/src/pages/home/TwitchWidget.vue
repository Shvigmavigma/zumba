<script setup>
// Floating Twitch picture-in-picture: draggable, collapsible (remembered per
// browser) and opening a full player. It floats over the page only while the
// channel is live: offline, a fixed pill covered the hero's actions and the
// race dates on a phone for no news at all; the channel stays in the footer.
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import { Maximize2, Minimize2, PlayCircle, Radio, X } from 'lucide-vue-next'
import { api } from '../../api'
import { safeHttpUrl } from '../../safeUrl'
import { validTwitchParent } from '../../twitchEmbed'
import LiquidGlass from '../../ui/fx/LiquidGlass.vue'

const { t } = useI18n()
const DEFAULT_STATUS = {
  channel_login: 'bmrlracing',
  channel_url: 'https://www.twitch.tv/bmrlracing',
  is_configured: false,
  is_live: false,
  status: 'channel',
  embed_type: 'channel',
  embed_value: 'bmrlracing',
  external_url: 'https://www.twitch.tv/bmrlracing',
  title: '',
  game_name: '',
  thumbnail_url: '',
  viewer_count: null
}
const MARGIN = 16
const PHONE_BOTTOM = 100

const saved = typeof localStorage === 'undefined' ? null : localStorage.getItem('twitchWidgetCollapsed')
const status = ref({ ...DEFAULT_STATUS })
const viewerOpen = ref(false)
const collapsed = ref(saved === null ? true : saved === 'true')
const position = ref({ x: 24, y: 120 })
const pip = ref(null)
const drag = ref(null)
const dragged = ref(false)
// Twitch drops old VOD thumbnails: a dead one leaves the screen's own backdrop.
const thumbFailed = ref(false)
let userMoved = false
const previewStart = Math.floor(Math.random() * 900) + 15

const parent = computed(() => validTwitchParent(typeof window === 'undefined' ? 'localhost' : window.location.hostname))
const canEmbed = computed(() => {
  if (!parent.value) return false
  if (status.value.is_live && status.value.embed_type === 'channel') return true
  return status.value.status === 'vod' && status.value.embed_type === 'video' && Boolean(status.value.embed_value)
})
const canPreview = computed(() => status.value.is_live && canEmbed.value)
const statusText = computed(() => {
  if (status.value.is_live) return t('twitch.live')
  if (status.value.status === 'vod') return t('twitch.latestVideo')
  return t('twitch.channel')
})
const title = computed(() => status.value.title || (status.value.status === 'vod' ? t('twitch.latestVideo') : t('twitch.channel')))
// The position goes in `translate`, not `transform`: the `scale` the glass
// swells with is applied on top of `transform`, so it scaled the offset too and
// the pill slid away from under the pointer (by ~30px near the right edge).
const style = computed(() => ({ translate: `${position.value.x}px ${position.value.y}px` }))

function formatTime(total) {
  return `${Math.floor(total / 3600)}h${Math.floor((total % 3600) / 60)}m${total % 60}s`
}

function embedSrc({ autoplay = false, preview = false } = {}) {
  if (!parent.value) return ''
  const params = new URLSearchParams({ parent: parent.value, muted: 'true', autoplay: autoplay ? 'true' : 'false' })
  if (status.value.embed_type === 'video' && status.value.embed_value) {
    params.set('video', status.value.embed_value)
    if (preview) params.set('time', formatTime(previewStart))
  } else {
    params.set('channel', status.value.channel_login || DEFAULT_STATUS.channel_login)
  }
  return `https://player.twitch.tv/?${params.toString()}`
}

function size() {
  if (collapsed.value) return { width: pip.value?.offsetWidth || 200, height: pip.value?.offsetHeight || 52 }
  const width = window.innerWidth <= 520 ? Math.max(280, window.innerWidth - 32) : 380
  return { width, height: Math.round(width * 0.56) + 64 }
}

function bottomMargin() {
  return window.innerWidth <= 760 ? PHONE_BOTTOM : MARGIN
}

function clamp(next = position.value) {
  const { width, height } = size()
  const maxX = Math.max(MARGIN, window.innerWidth - width - MARGIN)
  const maxY = Math.max(MARGIN, window.innerHeight - height - bottomMargin())
  position.value = { x: Math.min(Math.max(MARGIN, next.x), maxX), y: Math.min(Math.max(MARGIN, next.y), maxY) }
}

function placeDefault() {
  const { width, height } = size()
  clamp({ x: window.innerWidth - width - MARGIN, y: window.innerHeight - height - bottomMargin() })
}

function startDrag(event) {
  if (event.button !== undefined && event.button !== 0) return
  drag.value = { id: event.pointerId, sx: event.clientX, sy: event.clientY, bx: position.value.x, by: position.value.y }
  try {
    event.currentTarget.setPointerCapture?.(event.pointerId)
  } catch {
    // Synthetic events cannot capture; window listeners still track the drag.
  }
  window.addEventListener('pointermove', onDrag)
  window.addEventListener('pointerup', stopDrag, { once: true })
}

function onDrag(event) {
  const current = drag.value
  if (!current || current.id !== event.pointerId) return
  const dx = event.clientX - current.sx
  const dy = event.clientY - current.sy
  if (Math.abs(dx) + Math.abs(dy) > 5) {
    dragged.value = true
    userMoved = true
  }
  clamp({ x: current.bx + dx, y: current.by + dy })
}

function stopDrag() {
  drag.value = null
  window.removeEventListener('pointermove', onDrag)
}

function openFromWidget() {
  if (dragged.value) {
    dragged.value = false
    return
  }
  viewerOpen.value = true
}

function toggleCollapsed(event) {
  event?.stopPropagation()
  collapsed.value = !collapsed.value
  localStorage.setItem('twitchWidgetCollapsed', collapsed.value ? 'true' : 'false')
  requestAnimationFrame(() => (userMoved ? clamp() : placeDefault()))
}

function onKeydown(event) {
  if (event.key === 'Escape' && viewerOpen.value) {
    event.preventDefault()
    viewerOpen.value = false
  }
}

function onResize() {
  // Until the pilot drags it, the widget stays docked bottom-right.
  if (userMoved) clamp()
  else placeDefault()
}

// The pill grows once the status arrives ("Канал" turns into "Последняя
// запись") and when fonts load; it was placed for its first width and ran
// off the right edge. Any change of its size places it again.
let sizeObserver = null

onMounted(async () => {
  window.addEventListener('keydown', onKeydown)
  window.addEventListener('resize', onResize)
  placeDefault()
  sizeObserver = new ResizeObserver(() => {
    if (!drag.value) onResize()
  })
  try {
    status.value = { ...DEFAULT_STATUS, ...(await api('/twitch/status')) }
  } catch {
    status.value = { ...DEFAULT_STATUS }
  }
})

// The pill mounts only once the stream is known to be live: observe and dock it then.
watch(pip, async (element, previous) => {
  if (previous) sizeObserver?.unobserve(previous)
  if (!element) return
  sizeObserver?.observe(element)
  await nextTick()
  placeDefault()
})

onBeforeUnmount(() => {
  sizeObserver?.disconnect()
  window.removeEventListener('keydown', onKeydown)
  window.removeEventListener('resize', onResize)
  window.removeEventListener('pointermove', onDrag)
})
</script>

<template>
  <Teleport to="body">
    <div
      v-if="status.is_live"
      ref="pip"
      class="pip"
      :class="{ 'is-collapsed': collapsed, 'is-live': status.is_live, 'is-dragging': drag }"
      role="button"
      tabindex="0"
      :style="style"
      :title="t('twitch.dragHint')"
      @click="openFromWidget"
      @keydown.enter.prevent="viewerOpen = true"
      @keydown.space.prevent="viewerOpen = true"
      @pointerdown="startDrag"
    >
      <!-- Regular glass, as iOS uses under words: the backdrop is softened so
           the label wins over whatever passes behind, the rim still bends it. -->
      <LiquidGlass :bezel="collapsed ? 15 : 14" :blur="4" :lit="Boolean(drag)" />
      <span class="pip__head">
        <span class="pip__badge" :class="{ 'is-live': status.is_live }">
          <span class="ui-dot" :class="status.is_live ? 'ui-dot--red ui-dot--live' : ''"></span>{{ statusText }}
        </span>
        <span v-if="collapsed" class="pip__mini-title">Twitch</span>
        <button
          class="pip__toggle"
          type="button"
          :title="collapsed ? t('twitch.expandWidget') : t('twitch.collapseWidget')"
          :aria-label="collapsed ? t('twitch.expandWidget') : t('twitch.collapseWidget')"
          @click.stop="toggleCollapsed"
          @pointerdown.stop
        >
          <Maximize2 v-if="collapsed" :size="14" />
          <Minimize2 v-else :size="14" />
        </button>
      </span>
      <span v-if="!collapsed" class="pip__screen">
        <iframe v-if="canPreview" :src="embedSrc({ preview: true })" title="BMRL Twitch preview" allow="autoplay; fullscreen; picture-in-picture" scrolling="no"></iframe>
        <img v-else-if="status.thumbnail_url && !thumbFailed" :src="status.thumbnail_url" alt="" @error="thumbFailed = true" />
        <span class="pip__play"><PlayCircle :size="38" /></span>
      </span>
      <strong v-if="!collapsed" class="pip__title">{{ title }}</strong>
    </div>

    <Transition name="ui-fade">
      <div v-if="viewerOpen" class="player-backdrop" role="dialog" aria-modal="true" :aria-label="title" @click="viewerOpen = false">
        <div class="player ui-glass ui-glass--strong" @click.stop>
          <header class="player__head">
            <div>
              <span class="ui-eyebrow"><Radio :size="14" />Twitch</span>
              <h2 class="player__title">{{ title }}</h2>
            </div>
            <button class="ui-btn ui-btn--ghost ui-btn--icon" type="button" :aria-label="t('twitch.closePlayer')" @click="viewerOpen = false"><X :size="20" /></button>
          </header>
          <div v-if="canEmbed" class="player__frame">
            <iframe :src="embedSrc({ autoplay: status.is_live })" title="BMRL Twitch" allow="autoplay; fullscreen; picture-in-picture" allowfullscreen scrolling="no"></iframe>
          </div>
          <div v-else class="player__empty">
            <Radio :size="34" />
            <strong>{{ t('twitch.unavailable') }}</strong>
            <p>{{ t('twitch.playerUnavailable') }}</p>
            <a class="ui-btn ui-btn--primary" :href="safeHttpUrl(status.external_url) || safeHttpUrl(status.channel_url) || undefined" target="_blank" rel="noopener noreferrer">{{ t('twitch.openTwitch') }}</a>
          </div>
        </div>
      </div>
    </Transition>
  </Teleport>
</template>

<style scoped>
/* Clear liquid glass (ui/fx/LiquidGlass.vue): no plate of its own, the page
   shows through and bends at the rim; depth comes from a soft drop shadow. */
.pip {
  position: fixed;
  top: 0;
  left: 0;
  z-index: 55;
  display: grid;
  gap: 8px;
  width: 380px;
  max-width: calc(100vw - 32px);
  padding: 8px;
  border-radius: 24px;
  box-shadow:
    0 1px 3px rgba(0, 0, 0, 0.14),
    0 10px 30px rgba(0, 0, 0, 0.22);
  cursor: grab;
  isolation: isolate;
  touch-action: none;
  user-select: none;
  transition: width 420ms var(--ease-ios), box-shadow var(--dur-3) var(--ease-out), scale 420ms var(--ease-spring);
}

:root[data-theme='light'] .pip {
  box-shadow:
    0 1px 3px rgba(16, 36, 84, 0.08),
    0 10px 30px rgba(16, 36, 84, 0.14);
}

.pip > :not(.liquid-glass) {
  position: relative;
  z-index: 1;
}

/* As on iOS, glass does not move under a hovering pointer; held, it swells
   a little, lifts and its rim lights up, then springs back. */
.pip.is-dragging {
  cursor: grabbing;
  scale: 1.045;
  box-shadow:
    0 2px 6px rgba(0, 0, 0, 0.16),
    0 18px 44px rgba(0, 0, 0, 0.28);
}

.pip.is-collapsed {
  width: max-content;
  padding: 6px;
  border-radius: var(--r-pill);
}

@media (max-width: 760px) {
  .pip.is-collapsed .pip__mini-title {
    display: none;
  }
}

.pip.is-live {
  box-shadow:
    0 2px 6px rgba(0, 0, 0, 0.12),
    0 14px 34px rgba(0, 0, 0, 0.26),
    0 0 26px color-mix(in srgb, var(--bm-red) 28%, transparent);
}

.pip__head {
  display: flex;
  align-items: center;
  gap: 8px;
}

/* The status is a drop of Twitch colour inside the glass: tinted, lit along
   its top edge, no flat fill. */
.pip__badge {
  --tint: #9146ff;
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 6px 11px;
  border-radius: var(--r-pill);
  background: linear-gradient(
    180deg,
    color-mix(in srgb, var(--tint) 34%, transparent),
    color-mix(in srgb, var(--tint) 16%, transparent)
  );
  box-shadow:
    inset 0 1px 0 rgba(255, 255, 255, 0.22),
    inset 0 0 0 1px color-mix(in srgb, var(--tint) 38%, transparent);
  color: var(--c-text);
  font-family: var(--font-mono);
  font-size: 10.5px;
  font-weight: 600;
  letter-spacing: 0.08em;
  text-transform: uppercase;
  white-space: nowrap;
}

.pip__badge.is-live {
  --tint: var(--bm-red);
}

.pip__mini-title {
  flex: 1 1 auto;
  color: var(--c-text);
  font-size: 13px;
  font-weight: 600;
  text-shadow: 0 1px 2px light-dark(rgba(255, 255, 255, 0.6), rgba(0, 0, 0, 0.45));
}

.pip__toggle {
  display: grid;
  place-items: center;
  width: 30px;
  height: 30px;
  margin-left: auto;
  border: 0;
  border-radius: 50%;
  background: light-dark(rgba(255, 255, 255, 0.5), rgba(255, 255, 255, 0.07));
  box-shadow:
    inset 0 1px 0 light-dark(#fff, rgba(255, 255, 255, 0.2)),
    inset 0 0 0 1px light-dark(rgba(16, 36, 84, 0.1), rgba(255, 255, 255, 0.1));
  color: var(--c-text-2);
  cursor: pointer;
  transition: background-color var(--dur-2), color var(--dur-2), scale var(--dur-3) var(--ease-spring);
}

.pip__toggle:hover {
  background: light-dark(rgba(255, 255, 255, 0.85), rgba(255, 255, 255, 0.16));
  color: var(--c-text);
  scale: 1.08;
}

.pip__toggle:active {
  scale: 0.92;
}

.pip__screen {
  position: relative;
  display: block;
  aspect-ratio: 16 / 9;
  overflow: hidden;
  border-radius: 15px;
  background: radial-gradient(70% 70% at 50% 40%, #2a1858, #0a0614);
  box-shadow: 0 0 0 1px light-dark(rgba(16, 36, 84, 0.08), rgba(255, 255, 255, 0.08));
}

@media (prefers-reduced-motion: reduce) {
  .pip,
  .pip__toggle {
    scale: none !important;
  }
}

.pip__screen iframe,
.pip__screen img {
  width: 100%;
  height: 100%;
  border: 0;
  object-fit: cover;
  pointer-events: none;
}

.pip__play {
  position: absolute;
  inset: 0;
  display: grid;
  place-items: center;
  color: rgba(255, 255, 255, 0.9);
  transition: transform var(--dur-3) var(--ease-spring);
}

.pip:hover .pip__play {
  transform: scale(1.1);
}

.pip__title {
  padding: 0 6px 4px;
  text-shadow: 0 1px 2px light-dark(rgba(255, 255, 255, 0.6), rgba(0, 0, 0, 0.45));
  overflow: hidden;
  font-size: 13px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.player-backdrop {
  position: fixed;
  inset: 0;
  z-index: 120;
  display: grid;
  place-items: center;
  padding: 20px;
  background: rgba(2, 4, 9, 0.8);
  -webkit-backdrop-filter: blur(14px);
  backdrop-filter: blur(14px);
}

.player {
  display: grid;
  gap: 14px;
  width: min(1180px, 100%);
  padding: 16px;
  border-radius: var(--r-xl);
}

.player__head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.player__head > div {
  display: grid;
  gap: 6px;
}

.player__title {
  margin: 0;
  font-size: 18px;
}

.player__frame {
  aspect-ratio: 16 / 9;
  overflow: hidden;
  border-radius: var(--r-lg);
  background: #000;
}

.player__frame iframe {
  width: 100%;
  height: 100%;
  border: 0;
}

.player__empty {
  display: grid;
  justify-items: center;
  gap: 10px;
  padding: 48px 20px;
  color: var(--c-text-2);
  text-align: center;
}

.player__empty p {
  max-width: 50ch;
  margin: 0;
}
</style>
