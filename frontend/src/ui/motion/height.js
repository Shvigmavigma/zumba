// Height that glides when a block folds, unfolds or changes, so what is below
// does not jump. It animates layout, so it is for clicks, not for lists that
// change by themselves.
import { prefersReducedMotion } from './env'

const DURATION_MS = 280
const EASE_IOS = 'cubic-bezier(0.32, 0.72, 0, 1)'
const before = new WeakMap()
const running = new WeakMap()
let held = false
let anchorTimer = 0

/**
 * Keeps the page as tall as it is until the current update is over: measured
 * half-way through it could be found shorter, and its scroll would be thrown up.
 * Call it before the page changes.
 */
export function holdPage() {
  if (held || !window.scrollY) return
  held = true
  const page = document.documentElement
  const own = page.style.minHeight
  page.style.minHeight = `${page.scrollHeight}px`
  // What moves is animated from its old place: a scroll that the browser corrects by itself would be a second move.
  page.style.overflowAnchor = 'none'
  clearTimeout(anchorTimer)
  anchorTimer = setTimeout(() => page.style.removeProperty('overflow-anchor'), DURATION_MS + 40)
  queueMicrotask(() => {
    page.style.minHeight = own
    held = false
  })
}

/** Plays `el` from `from` px to the height it has now. */
export function glideHeight(el, from) {
  if (!from || prefersReducedMotion() || typeof el.animate !== 'function') return
  const last = running.get(el)
  // Started in this very update by another caller, who knew the height before it.
  if (last?.playState === 'running' && !last.currentTime) return
  // Clicked again half-way: measured without the glide that still runs.
  last?.cancel()
  const to = el.offsetHeight
  // An edge below the window moves unseen.
  if (Math.abs(from - to) <= 1 || el.getBoundingClientRect().top + Math.min(from, to) >= innerHeight) return
  // Cut at the bottom only. A grid keeps its rows: else it spreads them over spare height and squeezes them when short.
  const frame = { overflowY: 'clip', alignContent: 'start', gridAutoRows: 'max-content', minHeight: '0', maxHeight: 'none' }
  running.set(el, el.animate([{ ...frame, height: `${from}px` }, { ...frame, height: `${to}px` }], { duration: DURATION_MS, easing: EASE_IOS }))
}

/** v-glide-height="open": glides each time the value changes. */
export const vGlideHeight = {
  beforeUpdate(el, { value, oldValue }) {
    if (value === oldValue) return
    holdPage()
    before.set(el, el.offsetHeight)
  },
  updated(el) {
    if (!before.has(el)) return
    glideHeight(el, before.get(el))
    before.delete(el)
  }
}
