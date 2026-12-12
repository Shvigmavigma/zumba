// A tiny stand-in for Motion's shared-layout `layoutId`, used by the active
// and hover pills of the header, the mobile tab bar and SegmentedControl.
// When a pill unmounts it leaves its on-screen box under its id; the pill that
// mounts next under the same id starts from that box and springs to its own.
// It reads the box with getBoundingClientRect, which includes a running
// animation, so a pill caught mid-flight continues from where it is.
const boxes = new Map()
const MAX_AGE_MS = 500

/** @param {string} id @param {Element | null} element */
export function rememberBox(id, element) {
  if (!id || !element?.isConnected) return
  boxes.set(id, { rect: element.getBoundingClientRect(), time: performance.now() })
}

/** The box a pill with this id left a moment ago, if any. */
export function takeBox(id) {
  const entry = boxes.get(id)
  boxes.delete(id)
  return entry && performance.now() - entry.time < MAX_AGE_MS ? entry.rect : null
}

const easings = new Map()

/**
 * A damped spring from 0 to 1 sampled into a CSS linear() easing, with the time
 * it takes to settle. Falls back to an ease-out curve where linear() is not
 * supported.
 * @returns {{ easing: string, duration: number }}
 */
export function springEasing({ stiffness = 480, damping = 40, mass = 1 } = {}) {
  const key = `${stiffness}/${damping}/${mass}`
  if (easings.has(key)) return easings.get(key)
  const dt = 1 / 240
  const samples = [0]
  let x = 0
  let velocity = 0
  let time = 0
  while (time < 2) {
    const force = (-stiffness * (x - 1)) - (damping * velocity)
    velocity += (force / mass) * dt
    x += velocity * dt
    time += dt
    samples.push(x)
    if (Math.abs(1 - x) < 0.001 && Math.abs(velocity) < 0.01) break
  }
  const points = 40
  const step = (samples.length - 1) / points
  const values = Array.from({ length: points + 1 }, (_, index) => samples[Math.round(index * step)].toFixed(4))
  values[values.length - 1] = '1'
  const supported = typeof CSS !== 'undefined' && CSS.supports?.('transition-timing-function', 'linear(0, 1)')
  const result = {
    easing: supported ? `linear(${values.join(', ')})` : 'cubic-bezier(0.22, 1, 0.36, 1)',
    duration: Math.round(time * 1000)
  }
  easings.set(key, result)
  return result
}
