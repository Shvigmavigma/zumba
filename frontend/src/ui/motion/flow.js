// v-flow on a container: children that come fade in, children that go fade out
// where they stood, the rest slide to their new places and the height follows.
// It compares the children before and after each update, so a plain v-if or
// v-for inside needs nothing of its own. A child in a <Transition> keeps its own.
// v-flow="false" while the list is filtered by typing: that must answer at once.
import { prefersReducedMotion } from './env'
import { glideHeight, holdPage } from './height'

const EASE_OUT = 'cubic-bezier(0.22, 1, 0.36, 1)'
const EASE_IOS = 'cubic-bezier(0.32, 0.72, 0, 1)'
const before = new WeakMap()
const ghosts = new WeakSet()
const moves = new WeakMap()

/** Places from the layout, not from the screen: a running animation does not count. */
function places(el) {
  const list = new Map()
  for (const child of el.children) {
    // No offsetParent: hidden, or a fixed layer over the page.
    if (!child.offsetParent || ghosts.has(child) || /-(leave|enter)-active/.test(child.className)) continue
    const own = child.offsetParent === el
    list.set(child, { x: child.offsetLeft - (own ? 0 : el.offsetLeft), y: child.offsetTop - (own ? 0 : el.offsetTop), height: child.offsetHeight })
  }
  return list
}

/** How far a child still is from its place, when it was moving already. */
function offsetNow(child) {
  if (moves.get(child)?.playState !== 'running') return { x: 0, y: 0 }
  const { e, f } = new DOMMatrixReadOnly(getComputedStyle(child).transform)
  return { x: e, y: f }
}

/** What a row says, fields included. */
const content = (child) => [child.textContent, ...[...child.querySelectorAll('input, textarea, select')].map((field) => field.value)].join('\n')

/** Saved lists come back as new rows with the same content: those did not go or come. */
function pairRenewed(gone, come) {
  if (!gone.length || !come.length) return new Map()
  const old = new Map(gone.map((child) => [content(child), child]))
  return new Map(come.map((child) => [child, old.get(content(child))]).filter(([, twin]) => twin))
}

const fadeIn = (child) => child.animate([{ opacity: 0, transform: 'translateY(-8px) scale(0.985)', offset: 0 }], { duration: 260, easing: EASE_OUT })

/** A row added at the end of a long list: the page scrolls to it, and it comes in there. */
function waitForView(child) {
  child.style.opacity = '0'
  new IntersectionObserver((entries, observer) => {
    if (!entries.some((entry) => entry.isIntersecting)) return
    observer.disconnect()
    child.style.removeProperty('opacity')
    fadeIn(child)
  }).observe(child)
}

function fadeOut(el, child, rect) {
  Object.assign(child.style, { position: 'absolute', top: '0', left: '0', width: `${rect.width}px`, height: `${rect.height}px`, margin: '0', pointerEvents: 'none' })
  child.inert = true
  ghosts.add(child)
  el.append(child)
  const at = child.getBoundingClientRect()
  child.style.top = `${rect.top - at.top}px`
  child.style.left = `${rect.left - at.left}px`
  const remove = () => child.remove()
  child.animate([{ opacity: 1 }, { opacity: 0, transform: 'scale(0.98)' }], { duration: 160, fill: 'forwards' }).finished.then(remove, remove)
}

export const vFlow = {
  beforeUpdate(el, { value, oldValue }) {
    if (value === false || oldValue === false || prefersReducedMotion() || !el.offsetHeight) return
    holdPage()
    const children = places(el)
    for (const [child, place] of children) Object.assign(place, { shift: offsetNow(child), rect: child.getBoundingClientRect() })
    before.set(el, { children, height: el.offsetHeight })
  },
  updated(el) {
    const old = before.get(el)
    before.delete(el)
    if (!old || !el.offsetHeight) return
    const now = places(el)
    const gone = [...old.children.keys()].filter((child) => !child.isConnected)
    const come = [...now.keys()].filter((child) => !old.children.has(child))
    const twins = pairRenewed(gone, come)
    const { top } = el.getBoundingClientRect()
    const onScreen = ({ y, height }) => top + y < innerHeight && top + y + height > 0
    for (const [child, place] of now) {
      const from = old.children.get(child) || old.children.get(twins.get(child))
      if (!from) {
        // v-reveal brings its own entrance.
        if (child.style.opacity === '0') continue
        if (onScreen(place)) fadeIn(child)
        else if (come.length <= 3) waitForView(child)
        continue
      }
      if (Math.abs(from.x - place.x) < 1 && Math.abs(from.y - place.y) < 1) continue
      moves.get(child)?.cancel()
      if (!onScreen(place) && !onScreen(from)) continue
      const x = from.x - place.x + from.shift.x
      const y = from.y - place.y + from.shift.y
      moves.set(child, child.animate([{ transform: `translate(${x}px, ${y}px)`, offset: 0 }], { duration: 280, easing: EASE_IOS }))
    }
    const renewed = new Set(twins.values())
    for (const child of gone) {
      const { rect } = old.children.get(child)
      if (!renewed.has(child) && rect.top < innerHeight && rect.bottom > 0) fadeOut(el, child, rect)
    }
    glideHeight(el, old.height)
  }
}
