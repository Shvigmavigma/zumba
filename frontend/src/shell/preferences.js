import { ensureLocaleMessages } from '../i18n/locales'
import { computed, nextTick, ref, watch } from 'vue'
import { state } from '../store'
import { timeZoneOptions } from '../timezone'
import { prefersReducedMotion } from '../ui/motion/env'
import { browserStorage, pilotStillAsks, readTheme, saveTheme, themePilot } from './themePilot'
import { syncThemeColor } from './themeColor'

// A light theme taken "just this once" (ThemePilot.vue) is kept for this tab only.
let themeOnce = readTheme(browserStorage('localStorage'), browserStorage('sessionStorage')).once

// The theme being switched to while its transition runs: state.theme changes
// only inside the transition (620ms later), and a second click in between was
// compared with the old theme and lost.
const pendingTheme = ref(null)
/** The theme as chosen: the one under way, else the current one. Theme controls show this. */
export const chosenTheme = computed(() => pendingTheme.value ?? state.theme)

/**
 * Switches theme. Light goes through the GETPC pilot first (ThemePilot.vue),
 * unless he was told not to ask again.
 * @param {MouseEvent} [event]
 */
export function toggleTheme(event) {
  const next = chosenTheme.value === 'light' ? 'dark' : 'light'
  const origin = Number.isFinite(event?.clientX) ? { x: event.clientX, y: event.clientY } : null
  if (next === 'light' && pilotStillAsks(browserStorage('localStorage'))) {
    if (!themePilot.open) Object.assign(themePilot, { open: true, origin })
    return
  }
  switchTheme(next, origin)
}

/**
 * Applies a theme. Where the View Transitions API exists, the new theme grows
 * out of the pressed control as a circle.
 * @param {'light' | 'dark'} next
 * @param {{ x: number, y: number } | null} [origin]  where the theme control was pressed
 * @param {{ once?: boolean }} [options]  once: a light theme for this tab only, the saved choice stays
 */
export function switchTheme(next, origin = null, { once = false } = {}) {
  themeOnce = next === 'light' && once
  pendingTheme.value = next
  const apply = () => {
    state.theme = next
    if (pendingTheme.value === next) pendingTheme.value = null
  }
  if (!document.startViewTransition || prefersReducedMotion()) {
    apply()
    return
  }
  const x = origin?.x ?? window.innerWidth - 40
  const y = origin?.y ?? 40
  const radius = Math.hypot(Math.max(x, window.innerWidth - x), Math.max(y, window.innerHeight - y))
  const transition = document.startViewTransition(async () => {
    apply()
    await nextTick()
  })
  watchClicksDuring(transition)
  transition.ready.then(() => {
    document.documentElement.animate(
      { clipPath: [`circle(0px at ${x}px ${y}px)`, `circle(${radius}px at ${x}px ${y}px)`] },
      { duration: 620, easing: 'cubic-bezier(0.32, 0.72, 0, 1)', pseudoElement: '::view-transition-new(root)' }
    )
  }).catch(() => {})
}

/**
 * The whole page stops taking clicks while a document view transition runs:
 * a click in those 620ms reached only <html> and was lost (a quick second pick
 * of the theme, a link). Such a click now ends the circle at once and is passed
 * on to what is under the pointer once the new theme is in place.
 * @param {ViewTransition} transition
 */
function watchClicksDuring(transition) {
  const forward = (event) => {
    if (event.target !== document.documentElement) return
    const { clientX, clientY } = event
    transition.skipTransition()
    // Once the new theme is rendered, so the controls show it and compare with it.
    transition.updateCallbackDone.catch(() => {}).then(() => {
      const target = document.elementFromPoint(clientX, clientY)
      if (target && target !== document.documentElement) target.click()
    })
  }
  document.addEventListener('click', forward, true)
  transition.finished.finally(() => document.removeEventListener('click', forward, true))
}

/**
 * A theme picked from a control (the settings menu, the mobile sheet).
 * @param {'light' | 'dark'} value
 * @param {MouseEvent} [event]
 */
export function chooseTheme(value, event) {
  if (value !== chosenTheme.value) toggleTheme(event)
}

/** @param {'ru' | 'en'} value */
export function setLocale(value) {
  state.locale = value === 'en' ? 'en' : 'ru'
}

/** @param {string} value */
export function setTimeZone(value) {
  state.timeZone = timeZoneOptions.some((item) => item.value === value) ? value : 'Europe/Moscow'
}

/**
 * Persists theme, locale and time zone, keeping the document in sync.
 * @param {{ value: string }} locale vue-i18n locale ref
 */
export function syncPreferences(locale) {
  watch(() => state.theme, (value) => {
    const theme = value === 'light' ? 'light' : 'dark'
    document.documentElement.dataset.theme = theme
    syncThemeColor()
    saveTheme(theme, themeOnce, browserStorage('localStorage'), browserStorage('sessionStorage'))
  }, { immediate: true })

  watch(() => state.locale, async (value) => {
    const next = value === 'en' ? 'en' : 'ru'
    if (next !== value) {
      state.locale = next
      return
    }
    // Switching to a language whose copy has not loaded yet fetches it first.
    await ensureLocaleMessages(next).catch(() => {})
    if (state.locale !== next) return
    locale.value = next
    document.documentElement.lang = next
    localStorage.setItem('locale', next)
  }, { immediate: true })

  watch(() => state.timeZone, (value) => {
    const next = timeZoneOptions.some((item) => item.value === value) ? value : 'Europe/Moscow'
    if (next !== value) {
      state.timeZone = next
      return
    }
    localStorage.setItem('timeZone', next)
    localStorage.setItem('timeZonePreferenceVersion', '2')
  }, { immediate: true })
}
