import { ref } from 'vue'

// The published look. Change this one line to switch everybody.
const DEFAULT = 'slash'

// Keys follow the numbering of the approved references, 0 is the first version.
const KEYS = { 0: 'classic', 1: 'slash', 3: 'white' }
const names = Object.values(KEYS)
const STORE = 'wrapped-style'

function initial() {
  if (!import.meta.env.DEV) return DEFAULT
  const asked = new URLSearchParams(location.search).get('style')
  if (names.includes(asked)) {
    sessionStorage.setItem(STORE, asked)
    return asked
  }
  const stored = sessionStorage.getItem(STORE)
  return names.includes(stored) ? stored : DEFAULT
}

export const style = ref(initial())

/** Local comparison only: 1, 3 and 0 swap the look and keep the open slide. */
export function compareKey(event) {
  if (!import.meta.env.DEV || event.target.closest?.('input, textarea')) return
  if (event.altKey || event.ctrlKey || event.metaKey || !KEYS[event.key]) return
  style.value = KEYS[event.key]
  sessionStorage.setItem(STORE, style.value)
}
