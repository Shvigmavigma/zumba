// The browser's own bar (meta theme-color) wears the page's background, so it
// follows both the theme and the winter palette (the red ones are warmer than
// the blue). public/theme-init.js sets the same colour before the first paint.

/** Copies the page's current --c-bg into meta[name="theme-color"]. */
export function syncThemeColor() {
  if (typeof document === 'undefined') return
  const meta = document.querySelector('meta[name="theme-color"]')
  const background = getComputedStyle(document.documentElement).getPropertyValue('--c-bg').trim()
  if (meta && background) meta.setAttribute('content', background)
}
