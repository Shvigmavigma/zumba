<script setup>
// Snow lying on the cards of the page. The snow cannot live inside the
// cards (most of them clip what sticks out above them), so it lies on one
// layer over the page, each card's drifts placed on the card's top edge.
//
// It stays glued to its card: the layer re-reads the cards on every frame
// while anything that can move them is changing — a card fading in as it
// scrolls into view, lifting on hover, a page cross-fading, a card growing,
// a window resizing, a popover opening — and follows them exactly: position
// and scale from the card's box as drawn, opacity from the card and
// everything around it. Motion inside a card (a ticker, a carousel, a
// pulsing dot) does not wake it; when the page is still, it does nothing.
//
// Which cards: .ui-glass / .ui-card / .ui-panel and anything marked
// data-snow, at least 220×80, not inside another such card, in the page's
// own flow (not a popover, a dialog, something fixed, sticky or inside its
// own scroller). Snow steps aside while a popover hangs over a card's top.
import { onBeforeUnmount, onMounted, shallowRef } from 'vue'
import SnowDrifts from './SnowDrifts.vue'

const TARGETS = '.ui-glass, .ui-card, .ui-panel, [data-snow]'
const SKIP = '[data-no-snow], [role="dialog"], .popover__panel, .ui-modal, .ui-modal-backdrop'
const OVERLAYS = '.popover__panel, [role="dialog"], [role="listbox"], [role="menu"]'
const MIN_WIDTH = 220
const MIN_HEIGHT = 80

const caps = shallowRef([])
const ids = new WeakMap()
let nextId = 1
let targets = []
let collectNeeded = true
let frame = 0
let activeUntil = 0
let mutations = null
let resizes = null
let safety = 0

function idOf(element) {
  if (!ids.has(element)) ids.set(element, nextId++)
  return ids.get(element)
}

function inOwnFlow(element, root) {
  const own = getComputedStyle(element).position
  if (own === 'absolute' || own === 'fixed' || own === 'sticky') return false
  for (let node = element.parentElement; node && node !== root; node = node.parentElement) {
    const style = getComputedStyle(node)
    if (style.position === 'fixed' || style.position === 'sticky') return false
    const scrolls = /(auto|scroll)/.test(style.overflowX + style.overflowY)
    if (scrolls && (node.scrollWidth > node.clientWidth + 1 || node.scrollHeight > node.clientHeight + 1)) return false
  }
  return true
}

function collect(root) {
  targets = [...root.querySelectorAll(TARGETS)].filter((element) => (
    !element.closest(SKIP)
    && !element.parentElement?.closest(TARGETS)
    && inOwnFlow(element, root)
  ))
  if (resizes) {
    resizes.disconnect()
    for (const element of [root, document.documentElement, ...targets]) resizes.observe(element)
  }
}

// Whether a change at this node can move a card or its snow: the node is a
// card, holds one (a page, a section, a wrapper being revealed), or is part
// of a popover that may now hang over one. A ticker scrolling, a carousel
// turning or a dot pulsing inside a card cannot, and is let be.
function matters(node) {
  if (!(node instanceof Element)) return false
  if (node.closest(OVERLAYS)) return true
  return targets.some((target) => target === node || node.contains(target))
}

const brings = (node) => node instanceof Element && (node.matches(TARGETS) || !!node.querySelector(TARGETS))
const opens = (node) => node instanceof Element && (node.matches(OVERLAYS) || !!node.querySelector(OVERLAYS))

// What the card looks like right now: its opacity times that of everything
// around it (fade-ins, page cross-fades), hidden when it is turned in 3D.
function presence(element) {
  let opacity = 1
  for (let node = element; node && node !== document.body; node = node.parentElement) {
    const style = getComputedStyle(node)
    if (style.visibility === 'hidden' || style.display === 'none') return 0
    opacity *= Number(style.opacity)
    if (opacity < 0.01) return 0
  }
  const transform = getComputedStyle(element).transform
  if (transform.startsWith('matrix3d')) return 0
  const m = transform.match(/^matrix\(([^)]+)\)/)
  if (m) {
    const [, b, c] = m[1].split(',').map(Number)
    if (Math.abs(b) > 0.002 || Math.abs(c) > 0.002) return 0
  }
  return opacity
}

function measure() {
  const root = document.querySelector('.app__main')
  if (!root) return
  if (collectNeeded) {
    collect(root)
    collectNeeded = false
  }
  const overlays = [...document.querySelectorAll(OVERLAYS)].map((element) => element.getBoundingClientRect()).filter((rect) => rect.width)
  const sx = window.scrollX
  const sy = window.scrollY
  const next = []
  for (const element of targets) {
    if (!element.isConnected) {
      collectNeeded = true
      continue
    }
    const width = element.offsetWidth
    if (width < MIN_WIDTH || element.offsetHeight < MIN_HEIGHT) continue
    const rect = element.getBoundingClientRect()
    if (!rect.width) continue
    const style = getComputedStyle(element)
    const covered = overlays.some((o) => o.left < rect.right && o.right > rect.left && o.top < rect.top + 10 && o.bottom > rect.top - 16)
    next.push({
      key: idOf(element),
      x: Math.round((rect.left + sx) * 2) / 2,
      y: Math.round((rect.top + sy) * 2) / 2,
      width,
      scale: Math.round((rect.width / width) * 1000) / 1000,
      left: parseFloat(style.borderTopLeftRadius) || 0,
      right: parseFloat(style.borderTopRightRadius) || 0,
      opacity: covered ? 0 : Math.round(presence(element) * 100) / 100
    })
  }
  const current = caps.value
  const same = current.length === next.length && current.every((cap, i) => {
    const n = next[i]
    return cap.key === n.key && cap.x === n.x && cap.y === n.y && cap.width === n.width && cap.scale === n.scale
      && cap.opacity === n.opacity && cap.left === n.left && cap.right === n.right
  })
  if (!same) caps.value = next
}

function tick(now) {
  frame = 0
  if (document.hidden) return
  measure()
  if (now < activeUntil) frame = requestAnimationFrame(tick)
}

// Something may be moving: follow it frame by frame for a little while.
function wake(ms = 450) {
  activeUntil = Math.max(activeUntil, performance.now() + ms)
  if (!frame) frame = requestAnimationFrame(tick)
}

const onMotionStart = (event) => {
  if (matters(event.target)) wake(1200)
}
const onMotionEnd = (event) => {
  if (matters(event.target)) wake(150)
}
const onResize = () => {
  collectNeeded = true
  wake(300)
}
const onVisibility = () => {
  if (!document.hidden) wake(300)
}

onMounted(() => {
  const root = document.querySelector('.app__main')
  if (root) {
    // Cards and the pages that hold them coming and going, cards and their
    // wrappers changing class or style, popovers opening anywhere.
    mutations = new MutationObserver((records) => {
      let moved = false
      for (const record of records) {
        if (record.type === 'childList') {
          for (const node of [...record.addedNodes, ...record.removedNodes]) {
            if (root.contains(record.target) && brings(node)) {
              collectNeeded = true
              moved = true
            } else if (opens(node)) {
              moved = true
            }
          }
        } else if (matters(record.target)) {
          moved = true
        }
      }
      if (moved) wake()
    })
    mutations.observe(document.body, { subtree: true, childList: true, attributes: true, attributeFilter: ['style', 'class', 'hidden', 'open'] })
    // The page, the window and every card changing size.
    resizes = new ResizeObserver(() => wake(300))
    resizes.observe(root)
    resizes.observe(document.documentElement)
  }
  for (const type of ['transitionrun', 'animationstart']) document.addEventListener(type, onMotionStart, true)
  for (const type of ['transitionend', 'transitioncancel', 'animationend', 'animationcancel']) document.addEventListener(type, onMotionEnd, true)
  window.addEventListener('resize', onResize)
  document.addEventListener('visibilitychange', onVisibility)
  document.fonts?.ready.then(() => wake(300))
  // A slow look now and then for changes nothing announced (images loading).
  safety = window.setInterval(() => wake(60), 1500)
  wake(800)
})

onBeforeUnmount(() => {
  if (frame) cancelAnimationFrame(frame)
  mutations?.disconnect()
  resizes?.disconnect()
  for (const type of ['transitionrun', 'animationstart']) document.removeEventListener(type, onMotionStart, true)
  for (const type of ['transitionend', 'transitioncancel', 'animationend', 'animationcancel']) document.removeEventListener(type, onMotionEnd, true)
  window.removeEventListener('resize', onResize)
  document.removeEventListener('visibilitychange', onVisibility)
  window.clearInterval(safety)
})
</script>

<template>
  <Teleport to="body">
    <div class="snowlayer" aria-hidden="true">
      <div
        v-for="cap in caps"
        :key="cap.key"
        class="snowlayer__cap"
        :style="{ transform: `translate(${cap.x}px, ${cap.y}px) scale(${cap.scale})`, opacity: cap.opacity }"
      >
        <SnowDrifts :width="cap.width" :left="cap.left" :right="cap.right" :seed="cap.key * 7919 + cap.width" />
      </div>
    </div>
  </Teleport>
</template>

<style scoped>
.snowlayer {
  position: absolute;
  top: 0;
  left: 0;
  z-index: 30;
  width: 0;
  height: 0;
  pointer-events: none;
}

.snowlayer__cap {
  position: absolute;
  top: 0;
  left: 0;
  width: 0;
  height: 0;
  transform-origin: 0 0;
}
</style>
