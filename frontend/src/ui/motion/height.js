// Height that glides when a block folds or unfolds, so what is below it does
// not jump. It animates layout, so it is for rare clicks, not for lists that
// change by themselves.
import { prefersReducedMotion } from './env'

const DURATION_MS = 280
const EASE_IOS = 'cubic-bezier(0.32, 0.72, 0, 1)'
const before = new WeakMap()

/** Plays `el` from `from` px to the height it has now. */
export function glideHeight(el, from) {
  const to = el.offsetHeight
  if (!from || from === to || prefersReducedMotion() || typeof el.animate !== 'function') return
  // Clipped and top-aligned meanwhile: a grid would spread its rows over the spare height.
  const frame = { overflow: 'clip', alignContent: 'start' }
  el.animate([{ ...frame, height: `${from}px` }, { ...frame, height: `${to}px` }], { duration: DURATION_MS, easing: EASE_IOS })
}

/** v-glide-height="open": glides each time the value changes. */
export const vGlideHeight = {
  beforeUpdate(el, { value, oldValue }) {
    if (value !== oldValue) before.set(el, el.offsetHeight)
  },
  updated(el) {
    if (!before.has(el)) return
    glideHeight(el, before.get(el))
    before.delete(el)
  }
}
