import './curtain.css'

// The league and a pilot are separate routes, so no component lives through the
// change. The band does: it covers the old page, waits for the new one and opens it.
let curtain = null

const at = p => ({ transform: `translateX(calc(var(--travel) * ${p})) skewX(-25deg)` })

// Arrives at speed and leaves braking, so the single-coloured screen does not linger.
function slide(from, to) {
  const run = curtain.band.animate([at(from), at(to)], { duration: 520, easing: to ? 'cubic-bezier(.25,.1,.4,1)' : 'cubic-bezier(.6,0,.75,.9)', fill: 'both' })
  return run.finished.catch(() => {})
}

function remove() {
  curtain?.root.remove()
  curtain = null
}

export const covered = () => Boolean(curtain)

/** Resolves once nothing of the old page is visible. `side` is 1 from the right, -1 from the left. */
export function cover({ side, fill, band, lead }) {
  if (curtain) return curtain.closed
  const root = document.createElement('div')
  root.className = 'wrapped-curtain'
  root.setAttribute('aria-hidden', 'true')
  root.style.cssText = `--fill: ${fill}; --band: ${band}; --lead: ${lead}`
  root.append(document.createElement('div'))
  document.body.append(root)
  curtain = { root, band: root.firstChild, side }
  curtain.closed = slide(side, 0)
  return curtain.closed
}

/**
 * A page of Wrapped starts with the colour of the curtain, so at its top the curtain just
 * goes. Any other page (`away`) is uncovered by the band moving on.
 */
export async function open(band, away = false) {
  const mine = curtain
  if (!mine || mine.opening) return
  mine.opening = true
  // Back to a scrolled page: the router restores the place a moment after the change.
  const scrolled = history.state?.scroll?.top > 0
  if (scrolled || away) {
    if (scrolled) await new Promise(resolve => setTimeout(resolve, 215))
    else scrollTo(0, 0)
    // The first frames of a heavy page are not a good moment to start moving.
    await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)))
    if (band) mine.root.style.setProperty('--band', band)
    await slide(0, -mine.side)
  }
  if (curtain === mine) remove()
}

/** The visitor went somewhere else in the meantime. */
export const drop = remove
