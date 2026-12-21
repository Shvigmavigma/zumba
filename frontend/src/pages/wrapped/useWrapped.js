import { computed, inject, onMounted, onUnmounted, provide, reactive, ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useRoute } from 'vue-router'
import messages from './copy'
import { downloadCard } from './card'
import { loadFonts } from './fit'
import { preloadMedal } from '../../medals/catalog'

const KEY = Symbol('wrapped')
const VALID = /^[1-9]\d*$/
const source = (year, id) => '/wrapped-data/' + year + '/' + (id || 'league') + '.json'
const ahead = new Map()

/** Starts loading the next page while the transition still covers the current one. */
export function prepare(year, id) {
  if (id && !VALID.test(id)) return
  const request = fetch(source(year, id))
  request.catch(() => {})
  ahead.set(source(year, id), request)
}

/** Data, slide order and navigation, shared by every look of the page. */
export function provideWrapped() {
  const { locale } = useI18n({ messages })
  const { year, id } = useRoute().params
  const data = ref(null)
  const status = ref('loading')
  const index = ref(0)
  const backward = ref(false)
  const saving = ref(false)
  const failed = ref(false)
  // A direct link arrives with the title of the story, which is not for the rest of the site.
  const previousTitle = /BMRL Wrapped \d{4}$/.test(document.title) ? __SITE_TITLE__ : document.title
  const controller = new AbortController()

  const slides = computed(() => {
    const d = data.value
    if (!d || !id) return []
    const highlight = d.best && (!d.short || d.best.position <= 3)
    return ['cover', 'distance', (!d.short || !highlight) && (d.track || d.car) && 'favorites',
      highlight && 'best', d.rival && 'rival', d.trend && 'trend', d.honours?.length && 'honours', 'title'].filter(Boolean)
  })
  const last = computed(() => index.value === slides.value.length - 1)

  function jump(next) {
    if (next === index.value) return
    backward.value = next < index.value
    index.value = next
  }
  function step(delta) {
    jump(last.value && delta > 0 ? 0 : Math.max(0, index.value + delta))
  }

  async function load() {
    status.value = 'loading'
    if (id && !VALID.test(id)) {
      status.value = 'missing'
      return
    }
    try {
      const prepared = ahead.get(source(year, id))
      ahead.clear()
      const response = await (prepared || fetch(source(year, id), { signal: controller.signal }))
      if (response.status === 404 || response.headers.get('content-type')?.includes('text/html')) {
        status.value = 'missing'
        return
      }
      if (!response.ok) throw new Error('HTTP ' + response.status)
      const result = await response.json()
      if (result.year !== Number(year) || (id ? result.pilot?.id !== Number(id) : !result.pilots?.length)) throw new Error('Invalid snapshot')
      await loadFonts()
      if (controller.signal.aborted) return
      data.value = result
      // The slide shows its text even if a picture fails to load.
      for (const code of result.honours || []) preloadMedal(code).catch(() => {})
      document.title = (id ? result.pilot.name + ' · ' : '') + 'BMRL Wrapped ' + result.year
    } catch {
      status.value = 'error'
    }
  }

  /** `getCard` comes from the active look: each one draws its own poster. */
  async function save(getCard) {
    saving.value = true
    failed.value = false
    try {
      await downloadCard(await getCard(), data.value)
    } catch {
      failed.value = true
    } finally {
      saving.value = false
    }
  }

  function key(event) {
    if (!slides.value.length || event.altKey || event.ctrlKey || event.metaKey) return
    if (event.key === 'ArrowRight') step(1)
    if (event.key === 'ArrowLeft') step(-1)
  }
  let touch
  function touchstart(event) {
    touch = event.touches.length === 1 ? event.touches[0] : null
  }
  function touchend(event) {
    if (!touch) return
    const dx = event.changedTouches[0].clientX - touch.clientX
    const dy = event.changedTouches[0].clientY - touch.clientY
    if (Math.abs(dx) > 48 && Math.abs(dx) > Math.abs(dy) * 1.5) step(dx < 0 ? 1 : -1)
    touch = null
  }

  onMounted(() => {
    document.documentElement.lang = locale.value
    load()
    window.addEventListener('keydown', key)
  })
  onUnmounted(() => {
    controller.abort()
    document.title = previousTitle
    window.removeEventListener('keydown', key)
  })

  const wrapped = reactive({ year, id, data, status, index, backward, saving, failed, slides, last, jump, step, load, save, touchstart, touchend })
  provide(KEY, wrapped)
  return wrapped
}

export const useWrapped = () => inject(KEY)

/** Renders a poster once and retries after a failure. */
export function cardCache(create) {
  let card
  return () => {
    card ??= create().catch(error => {
      card = null
      throw error
    })
    return card
  }
}
