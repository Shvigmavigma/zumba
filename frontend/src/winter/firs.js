// Snowy firs for the footer, drawn from a seed: each tree a stack of whorls
// of branches (pointed tips, rounded notches between them, lower whorls
// wider), snow lying on the upper slopes of every whorl with a lumpy lower
// border, and a small lump of snow on each branch tip.
import { seeded, smoothPath } from './snowShapes.js'

const round = (value) => Math.round(value * 100) / 100
const lerp = (a, b, t) => a + (b - a) * t

function quad(p0, c, p1, t) {
  const u = 1 - t
  return [u * u * p0[0] + 2 * u * t * c[0] + t * t * p1[0], u * u * p0[1] + 2 * u * t * c[1] + t * t * p1[1]]
}

/**
 * One fir standing at `x` with its foot at `base`, `height` tall.
 * @returns {{ tiers: { d: string, snow: string, shadow: string, tips: number[][] }[], trunk: object, crown: number[], spiral: (t:number, turn:number) => number[] }}
 */
export function fir({ x, base, height, seed = 1, slim = 1 }) {
  const random = seeded(seed)
  const n = Math.max(4, Math.min(8, Math.round(height / 11)))
  const width = height * lerp(0.56, 0.66, random()) * slim
  const top = base - height
  const crownBottom = base - height * 0.1
  const lean = lerp(-0.6, 0.6, random())
  const tiers = []
  for (let k = 0; k < n; k += 1) {
    const apexY = top + (crownBottom - top) * (k / n) * 0.9
    const bottomY = top + (crownBottom - top) * ((k + 1) / n) + height * 0.025
    const half = (width / 2) * (0.3 + 0.7 * ((k + 1) / n) ** 0.92) * lerp(0.92, 1.08, random())
    const cx = x + lean * (k / n)
    const apex = [cx + (k ? lerp(-0.6, 0.6, random()) : 0), apexY]
    const tierH = bottomY - apexY
    const right = [cx + half, bottomY + tierH * 0.08]
    const left = [cx - half * lerp(0.94, 1.06, random()), bottomY + tierH * 0.08]
    const rightCtl = [cx + half * 0.32, apexY + tierH * 0.66]
    const leftCtl = [cx - half * 0.32, apexY + tierH * 0.66]

    // Bottom edge: branch tips (pointed) and notches (rounded) between them,
    // the middle drawn up a little where the whorl tucks under.
    const count = 3 + Math.floor(half / 7)
    const tips = []
    for (let i = 0; i <= count; i += 1) {
      const s = i / count
      const tx = lerp(right[0], left[0], s) + (i && i < count ? lerp(-1, 1, random()) : 0)
      const centre = 1 - (2 * s - 1) ** 2
      tips.push([tx, lerp(right[1], left[1], s) - centre * tierH * 0.12 + lerp(-0.6, 0.8, random())])
    }
    let d = `M ${round(apex[0])} ${round(apex[1])} Q ${round(rightCtl[0])} ${round(rightCtl[1])} ${round(right[0])} ${round(right[1])}`
    for (let i = 0; i < tips.length - 1; i += 1) {
      const a = tips[i]
      const b = tips[i + 1]
      const notch = [(a[0] + b[0]) / 2, Math.min(a[1], b[1]) - tierH * lerp(0.2, 0.32, random())]
      d += ` Q ${round(notch[0] + (a[0] - b[0]) * 0.15)} ${round(notch[1])} ${round(notch[0])} ${round(notch[1])} Q ${round(notch[0] - (a[0] - b[0]) * 0.15)} ${round(notch[1])} ${round(b[0])} ${round(b[1])}`
    }
    d += ` Q ${round(leftCtl[0])} ${round(leftCtl[1])} ${round(apex[0])} ${round(apex[1])} Z`

    // Snow on the upper slopes: from partway down the left side, over the
    // apex, partway down the right; its lower border hangs in lumps.
    const reach = lerp(0.62, 0.8, random())
    const snowLeft = quad(apex, leftCtl, left, reach)
    const snowRight = quad(apex, rightCtl, right, reach)
    const sideL = Array.from({ length: 5 }, (_, i) => quad(left, leftCtl, apex, (1 - reach) + reach * (i / 4)))
    const sideR = Array.from({ length: 5 }, (_, i) => quad(apex, rightCtl, right, reach * (i / 4)))
    const lumps = 3 + Math.floor(half / 9)
    const under = []
    for (let i = 0; i <= lumps * 2; i += 1) {
      const s = i / (lumps * 2)
      const ux = lerp(snowRight[0], snowLeft[0], s)
      const depth = tierH * lerp(0.3, 0.46, random()) * (0.55 + 0.45 * Math.sin(Math.PI * s))
      const hang = i % 2 ? depth * 1.18 : depth * 0.8
      under.push([ux, lerp(snowRight[1], snowLeft[1], s) - tierH * reach * 0.42 + hang * 0.55])
    }
    const snow = `${smoothPath([...sideL, ...sideR.slice(1)])}${smoothPath(under, { move: false })} Z`
    const shadow = smoothPath(tips)
    tiers.push({ d, snow, shadow, tips: tips.filter((_, i) => i % 2 === 0).map(([tx, ty]) => [round(tx), round(ty - 0.8)]), half, apex, bottomY })
  }

  return {
    // Top whorl first in the list; draw them in reverse so each whorl hangs over the one below.
    tiers,
    trunk: { x: round(x - height * 0.035), y: round(crownBottom - 2), w: round(height * 0.07), h: round(base - crownBottom + 4) },
    crown: [round(x), round(top)],
    // A point on the tree's surface for a garland: t from top (0) to bottom
    // (1), turning around it; `front` tells whether it faces the viewer.
    spiral(t, turns = 2.4, phase = 0) {
      const y = top + (crownBottom - top) * t
      const r = (width / 2) * (0.18 + 0.82 * t) * 0.86
      const a = Math.PI * 2 * turns * t + phase
      return [round(x + lean * t + Math.sin(a) * r), round(y + Math.cos(a) * 1.4), Math.cos(a) > -0.25]
    }
  }
}

/**
 * Two clumps of firs standing on a box's top edge, one by each corner (one,
 * by the right corner, on a narrow box), clear of the rounded corners. Each
 * clump is three rows deep — far firs in the haze, a back row, a front row —
 * and rises towards its corner, so the wood frames the box and thins out
 * towards the middle. The tallest front fir of each clump is to be dressed.
 * @returns {{ far: object[], back: object[], front: object[], dressed: object[], clumps: number[][] }}
 */
export function forest(width, { seed = 2027, radius = 30, height = 92 } = {}) {
  const random = seeded(seed)
  const inner = [radius + 6, width - radius - 6]
  const span = Math.max(90, Math.min(width * 0.25, 340))
  // [from, to, the side its corner is on].
  const clumps = width < 520
    ? [[Math.max(inner[0], inner[1] - Math.max(span, width * 0.42)), inner[1], 1]]
    : [[inner[0], inner[0] + span, -1], [inner[1] - span, inner[1], 1]]
  const far = []
  const back = []
  const front = []
  clumps.forEach(([from, to, side], c) => {
    // 1 by the corner, down to 0 at the clump's inner end.
    const rise = (x) => Math.min(1, Math.max(0, side < 0 ? (to - x) / (to - from) : (x - from) / (to - from)))
    const row = (list, { scale, low, gap, base, slim, margin }) => {
      let x = from + margin
      while (x < to - margin * 0.5) {
        const h = height * scale * lerp(low, 1, rise(x) ** 1.1) * lerp(0.86, 1.1, random())
        list.push({ ...fir({ x, base, height: h, seed: Math.floor(random() * 1e9), slim }), clump: c, h })
        x += h * lerp(gap[0], gap[1], random())
      }
    }
    row(far, { scale: 0.9, low: 0.5, gap: [0.42, 0.6], base: -5, slim: 0.9, margin: 10 })
    row(back, { scale: 0.76, low: 0.45, gap: [0.38, 0.56], base: -2, slim: 0.95, margin: 4 })
    row(front, { scale: 1, low: 0.4, gap: [0.46, 0.68], base: 1, slim: 1, margin: 14 })
  })
  const dressed = clumps
    .map((_, c) => front.filter((tree) => tree.clump === c).sort((a, b) => b.h - a.h)[0])
    .filter(Boolean)
  return { far, back, front, dressed, clumps }
}
