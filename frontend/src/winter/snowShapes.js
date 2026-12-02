// Shapes of the winter dress, drawn from a seed so that every card keeps its
// own snow and every redraw draws the same one.

/** A small seeded random generator (mulberry32). */
export function seeded(seed) {
  let a = (Number(seed) || 1) >>> 0
  return () => {
    a = (a + 0x6d2b79f5) >>> 0
    let t = Math.imul(a ^ (a >>> 15), 1 | a)
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296
  }
}

const round = (value) => Math.round(value * 100) / 100
const lerp = (a, b, t) => a + (b - a) * t
const smoothstep = (a, b, x) => {
  const t = Math.min(1, Math.max(0, (x - a) / (b - a)))
  return t * t * (3 - 2 * t)
}

/**
 * The top edge of a box `width` wide with top corner radii `left` and
 * `right`: how far below the box's top line the edge runs at x (0 on the
 * straight part, rising to the radius at the very ends of the corners).
 */
export function edgeY(x, width, left, right) {
  if (x < left) {
    const dx = left - x
    return left - Math.sqrt(Math.max(0, left * left - dx * dx))
  }
  if (x > width - right) {
    const dx = x - (width - right)
    return right - Math.sqrt(Math.max(0, right * right - dx * dx))
  }
  return 0
}

function edgeFrame(x, width, left, right) {
  const y = edgeY(x, width, left, right)
  const h = 0.25
  const slope = (edgeY(Math.min(width, x + h), width, left, right) - edgeY(Math.max(0, x - h), width, left, right)) / (2 * h)
  const length = Math.hypot(slope, 1)
  // Outward normal: up on the straight part, tilting out over the corners.
  return { y, slope, nx: slope / length, ny: -1 / length }
}

/** A smooth path through points (Catmull–Rom turned into cubic Béziers). */
export function smoothPath(points, { move = true } = {}) {
  if (points.length < 2) return ''
  let d = move ? `M ${round(points[0][0])} ${round(points[0][1])}` : ` L ${round(points[0][0])} ${round(points[0][1])}`
  for (let i = 0; i < points.length - 1; i += 1) {
    const p0 = points[i - 1] || points[i]
    const p1 = points[i]
    const p2 = points[i + 1]
    const p3 = points[i + 2] || p2
    const c1 = [p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6]
    const c2 = [p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6]
    d += ` C ${round(c1[0])} ${round(c1[1])} ${round(c2[0])} ${round(c2[1])} ${round(p2[0])} ${round(p2[1])}`
  }
  return d
}

/**
 * Snow lying on the top edge of a box: drifts with gaps between them, as
 * snow really settles, each one a soft mound that thins to nothing at its
 * ends; where the edge curves into a rounded corner the snow follows the
 * curve and slides off it as it steepens. Coordinates: x across the box,
 * y = 0 on the box's top line (snow above it is negative).
 * @returns {{ rise: number, drop: number, drifts: object[], crumbs: object[] }}
 *   `rise`: how far the snow reaches above the top line, `drop`: below it.
 */
export function snowDrifts(width, { seed = 1, left = 16, right = 16, depth, coverage = 0.62 } = {}) {
  const random = seeded(seed)
  const scale = Math.min(1, Math.max(0.55, width / 420))
  const deepest = depth ?? lerp(5.5, 9, random()) * scale
  // Snow stays on a gentle slope and slides off a steep one.
  const holds = (slope) => 1 - smoothstep(0.3, 1.25, Math.abs(slope))

  // Where on a corner the slope gets too steep for snow to stay: drifts end
  // there instead of trailing down the curve.
  const steepAt = (r) => (r > 0 ? r - r / Math.sqrt(1 + 1.1 * 1.1) : 0)
  const start = steepAt(left) * 0.85
  const end = width - steepAt(right) * 0.85
  const spans = []
  let x = start + left * lerp(0, 0.25, random())
  const meanDrift = lerp(70, 150, random()) * scale
  const meanGap = meanDrift * (1 - coverage) / coverage
  if (random() < 0.45) x += meanGap * random()
  while (x < end - 12) {
    const length = Math.min(end - x, meanDrift * lerp(0.45, 1.6, random() ** 1.3))
    if (length >= 14) spans.push([x, x + length])
    x += length + meanGap * lerp(0.35, 1.7, random())
  }

  const drifts = spans.map(([a, b]) => buildDrift(a, b, random() < 0.55))
  // A few loose crumbs in the gaps: tiny lumps, not whole drifts.
  const crumbs = []
  for (let i = 0; i < spans.length - 1; i += 1) {
    if (random() < 0.45) continue
    const gapFrom = spans[i][1]
    const gapTo = spans[i + 1][0]
    if (gapTo - gapFrom < 14) continue
    const size = lerp(5, 11, random())
    const at = lerp(gapFrom + 3, gapTo - size - 3, random())
    crumbs.push(buildDrift(at, at + size, false, true))
  }

  return {
    rise: Math.ceil(Math.max(0, ...drifts.map((item) => item.rise)) + 2),
    drop: Math.ceil(Math.max(2, ...drifts.map((item) => item.drop)) + 5),
    drifts,
    crumbs
  }

  function buildDrift(a, b, sags, small = false) {
    const length = b - a
    const height = small
      ? lerp(1.4, 2.6, random())
      : deepest * lerp(0.55, 1.15, random()) * Math.min(1, 0.45 + length / 160)
    const lumps = Array.from({ length: 1 + Math.floor(length / 45) }, () => ({ at: random(), size: lerp(0.12, 0.38, random()), width: lerp(0.08, 0.2, random()) }))
    const sag = sags ? { at: lerp(0.25, 0.75, random()), width: lerp(0.07, 0.14, random()), depth: lerp(1.2, 2.6, random()) } : null
    // Fine grain on the surface, so it reads as packed flakes, not plastic.
    const grain = [random() * 6.28, random() * 6.28]
    const steps = Math.max(small ? 6 : 8, Math.round(length / 3))
    const top = []
    const bottom = []
    let rise = 0
    let drop = 0
    for (let i = 0; i <= steps; i += 1) {
      const u = i / steps
      const px = a + length * u
      const frame = edgeFrame(px, width, left, right)
      const body = Math.sin(Math.PI * u) ** (small ? 0.8 : 0.62)
      const lump = lumps.reduce((sum, item) => sum + item.size * Math.exp(-(((u - item.at) / item.width) ** 2)), 0)
      const fine = small ? 0 : 0.07 * Math.sin(px * 0.9 + grain[0]) + 0.05 * Math.sin(px * 1.7 + grain[1])
      const thickness = height * Math.max(0, Math.min(1.25, body * (0.82 + lump + fine))) * holds(frame.slope)
      // The underside sits just over the edge (so it covers the border line)
      // and here and there sags a little further down the front.
      const over = (small ? 0.5 : 0.9) + 0.9 * body + (sag ? sag.depth * Math.exp(-(((u - sag.at) / sag.width) ** 2)) * body : 0)
      top.push([px + frame.nx * thickness, frame.y + frame.ny * thickness])
      bottom.push([px - frame.nx * over, frame.y - frame.ny * over])
      rise = Math.max(rise, -(frame.y + frame.ny * thickness))
      drop = Math.max(drop, frame.y - frame.ny * over)
    }
    const d = `${smoothPath(top)}${smoothPath([...bottom].reverse(), { move: false })} Z`
    // The crust: the top surface between the drift's thin ends, to light it.
    const crust = small ? '' : smoothPath(top.slice(Math.round(steps * 0.08), Math.round(steps * 0.92) + 1))
    const base = small ? '' : smoothPath(bottom)
    const glints = small ? [] : Array.from({ length: length > 60 ? 1 + Math.floor(random() * 2) : random() < 0.4 ? 1 : 0 }, () => {
      const at = Math.round(lerp(0.2, 0.8, random()) * steps)
      return { x: round(top[at][0]), y: round(top[at][1] + lerp(0.8, 2.2, random())), delay: round(random() * 9) }
    })
    return { d, crust, base, glints, rise, drop, from: a, to: b }
  }
}

/**
 * Icicles along the bottom edge of a box `width` px wide, between its
 * rounded corners, in small clusters as meltwater makes them: the longest
 * in the middle of a cluster, shorter ones around it, bare eave between.
 * @returns {{ x: number, w: number, h: number }[]}
 */
export function icicles(width, { seed = 7, radius = 22, maxLength = 16 } = {}) {
  const random = seeded(seed)
  const list = []
  let x = radius + 8 + random() * 30
  while (x < width - radius - 14) {
    const count = 2 + Math.floor(random() * 5)
    const peak = maxLength * lerp(0.55, 1, random())
    for (let i = 0; i < count && x < width - radius - 8; i += 1) {
      const centred = 1 - Math.abs((i - (count - 1) / 2) / Math.max(1, count / 2))
      const h = Math.max(2.5, peak * lerp(0.3, 1, centred) * lerp(0.7, 1.05, random()))
      list.push({ x: round(x), w: round(lerp(2.6, 4.8, h / maxLength) + random()), h: round(h) })
      x += lerp(4.5, 9, random())
    }
    x += lerp(40, 130, random())
  }
  return list
}

/** The path of one icicle hanging from (x, 0): a tapering, slightly uneven spike. */
export function iciclePath({ x, w, h }) {
  const half = w / 2
  const kink = h * 0.42
  return `M ${round(x - half)} 0 C ${round(x - half)} ${round(kink * 0.6)}, ${round(x - half * 0.55)} ${round(kink)}, ${round(x - half * 0.4)} ${round(kink * 1.25)} C ${round(x - half * 0.2)} ${round(h * 0.8)}, ${round(x - 0.35)} ${round(h * 0.96)}, ${round(x)} ${round(h)} C ${round(x + 0.35)} ${round(h * 0.96)}, ${round(x + half * 0.3)} ${round(h * 0.72)}, ${round(x + half * 0.45)} ${round(kink * 1.15)} C ${round(x + half * 0.6)} ${round(kink * 0.9)}, ${round(x + half)} ${round(kink * 0.55)}, ${round(x + half)} 0 Z`
}
