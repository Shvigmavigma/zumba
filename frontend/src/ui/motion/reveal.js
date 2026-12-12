// v-reveal and v-split run on the Web Animations API: they ship with every
// page, and the browser's own animations keep a whole animation library out of
// the first download while running on the compositor.
import { onceInView, prefersReducedMotion } from './env'

const DEFAULTS = { y: 22, blur: 8, scale: 1, delay: 0, duration: 900 }
// anime.js "outExpo", which these effects used before.
const OUT_EXPO = 'cubic-bezier(0.16, 1, 0.3, 1)'
const cleanups = new WeakMap()

function clearInlineMotion(el) {
  el.style.removeProperty('opacity')
  el.style.removeProperty('transform')
  el.style.removeProperty('filter')
  el.style.removeProperty('will-change')
}

/**
 * v-reveal — fades an element up out of a soft blur the first time it enters
 * the viewport. Accepts a number (delay in ms) or { y, blur, scale, delay, duration }.
 */
export const vReveal = {
  mounted(el, binding) {
    if (prefersReducedMotion()) return
    const options = { ...DEFAULTS, ...(typeof binding.value === 'number' ? { delay: binding.value } : binding.value || {}) }
    const from = {
      opacity: 0,
      transform: `translate3d(0, ${options.y}px, 0) scale(${options.scale})`,
      ...(options.blur ? { filter: `blur(${options.blur}px)` } : {})
    }
    Object.assign(el.style, from, { willChange: 'opacity, transform, filter' })
    const stop = onceInView(el, () => {
      if (typeof el.animate !== 'function') {
        clearInlineMotion(el)
        return
      }
      const to = { opacity: 1, transform: 'translate3d(0, 0, 0) scale(1)', ...(options.blur ? { filter: 'blur(0px)' } : {}) }
      const animation = el.animate([from, to], {
        duration: options.duration,
        delay: options.delay,
        easing: OUT_EXPO,
        fill: 'backwards'
      })
      // The animation holds the hidden state through its delay, so the inline
      // styles can go now.
      clearInlineMotion(el)
      el.style.willChange = 'opacity, transform, filter'
      const done = () => el.style.removeProperty('will-change')
      animation.finished.then(done, done)
    })
    cleanups.set(el, stop)
  },
  unmounted(el) {
    cleanups.get(el)?.()
    cleanups.delete(el)
  }
}

const VISUALLY_HIDDEN = 'position:absolute;overflow:hidden;clip:rect(0 0 0 0);clip-path:inset(50%);width:1px;height:1px;white-space:nowrap;'

/** Splits an element's text into per-letter spans, each word clipped, with a hidden copy for screen readers. */
function splitChars(el) {
  const text = el.textContent
  const fragment = document.createDocumentFragment()
  const chars = []
  const accessible = document.createElement('span')
  accessible.style.cssText = VISUALLY_HIDDEN
  accessible.textContent = text
  fragment.appendChild(accessible)
  for (const part of text.split(/(\s+)/)) {
    if (!part) continue
    if (/^\s+$/.test(part)) {
      fragment.appendChild(document.createTextNode(part))
      continue
    }
    const clip = document.createElement('span')
    clip.style.cssText = 'display:inline-block;overflow:clip;'
    clip.setAttribute('aria-hidden', 'true')
    const word = document.createElement('span')
    word.style.display = 'inline-block'
    for (const letter of Array.from(part)) {
      const char = document.createElement('span')
      char.style.display = 'inline-block'
      char.textContent = letter
      word.appendChild(char)
      chars.push(char)
    }
    clip.appendChild(word)
    fragment.appendChild(clip)
  }
  el.textContent = ''
  el.appendChild(fragment)
  return { chars, revert: () => { el.textContent = text } }
}

/**
 * v-split — splits a heading into characters and lets them rise into place,
 * like a timing board flipping. Text that later changes reactively simply
 * replaces the split markup, so the heading always shows the right words.
 */
export const vSplit = {
  mounted(el, binding) {
    if (prefersReducedMotion() || !el.textContent.trim() || typeof el.animate !== 'function') return
    const options = { delay: 0, stagger: 22, ...(typeof binding.value === 'number' ? { delay: binding.value } : binding.value || {}) }
    const splitter = splitChars(el)
    el.style.visibility = 'hidden'
    const stop = onceInView(el, () => {
      el.style.visibility = ''
      const animations = splitter.chars.map((char, index) => char.animate([
        { transform: 'translateY(110%) rotate(8deg)', opacity: 0 },
        { transform: 'translateY(0%) rotate(0deg)', opacity: 1 }
      ], { duration: 900, delay: options.delay + (index * options.stagger), easing: OUT_EXPO, fill: 'backwards' }))
      // Only restore the plain text if Vue has not already replaced it.
      const restore = () => { if (el.contains(splitter.chars[0])) splitter.revert() }
      Promise.all(animations.map((animation) => animation.finished)).then(restore, () => {})
    })
    cleanups.set(el, () => {
      stop()
      el.style.visibility = ''
    })
  },
  unmounted(el) {
    cleanups.get(el)?.()
    cleanups.delete(el)
  }
}
