// Keeps a leaving block where it is on screen while it fades, out of the flow,
// so the next one takes its place at once and the two cross. With
// mode="out-in" the screen stood empty between the old block and the new one.
import { queuePostFlushCb } from 'vue'
import { glideHeight, holdPage } from './height'

/** Heights before the update that runs now. */
const heights = new Map()

/** The blocks differ in height: what holds them glides from the one to the other. */
function glideParent(parent, height = parent?.offsetHeight) {
  if (!height || heights.has(parent)) return
  heights.set(parent, height)
  queuePostFlushCb(() => {
    if (parent.isConnected) glideHeight(parent, height)
    // Kept to the end of the update: the enter hook, which runs later, must see it.
    queueMicrotask(() => heights.delete(parent))
  })
}

/** @param {HTMLElement} el @param {'absolute' | 'fixed'} position  fixed: also through a scroll of the page */
function pin(el, position) {
  const from = el.getBoundingClientRect()
  // The next block is not in the page yet.
  holdPage()
  Object.assign(el.style, { position, top: '0', left: '0', width: `${from.width}px`, height: `${from.height}px`, margin: '0', pointerEvents: 'none' })
  // Measured, not computed: whichever parent the offsets count from, it lands where it was.
  const to = el.getBoundingClientRect()
  el.style.top = `${from.top - to.top}px`
  el.style.left = `${from.left - to.left}px`
}

function unpin(el) {
  for (const name of ['position', 'top', 'left', 'width', 'height', 'margin', 'pointer-events']) el.style.removeProperty(name)
}

const leaving = (position) => ({
  onBeforeLeave: (el) => {
    if (position === 'absolute') glideParent(el.parentElement)
    pin(el, position)
  },
  // A v-show block stays in the page and comes back later.
  onAfterLeave: unpin,
  onLeaveCancelled: unpin
})

/** Props for a <Transition> without a mode: `v-bind="pinned"`. */
export const pinned = {
  ...leaving('absolute'),
  // v-show may bring the next block in before it takes the old one away.
  onBeforeEnter: (el) => { if (el.parentElement) glideParent(el.parentElement) },
  // Nothing left before it (a message, a form that opens): the height without it is the start.
  onEnter: (el) => {
    const parent = el.parentElement
    if (!parent || heights.has(parent)) return
    const { display } = el.style
    el.style.display = 'none'
    const height = parent.offsetHeight
    el.style.display = display
    glideParent(parent, height)
  }
}
/** The same for a whole view, whose page scrolls to its top meanwhile. */
export const pinnedView = leaving('fixed')
