// Geometry shared by the medal artworks (viewBox 0 0 200 280).

const round = (value) => Math.round(value * 100) / 100

/**
 * An octagon with 45° chamfers inside [x0, x1] × [y0, y1], each chamfer `c`
 * long along the edges, moved `inset` inwards (an engraved border, a bevel).
 * @returns {number[][]} eight corner points, clockwise from the top left
 */
export function octagon(x0, y0, x1, y1, c, inset = 0) {
  const k = inset * (Math.SQRT2 - 1)
  const l = x0 + inset
  const r = x1 - inset
  const t = y0 + inset
  const b = y1 - inset
  return [
    [x0 + c + k, t], [x1 - c - k, t],
    [r, y0 + c + k], [r, y1 - c - k],
    [x1 - c - k, b], [x0 + c + k, b],
    [l, y1 - c - k], [l, y0 + c + k]
  ].map(([x, y]) => [round(x), round(y)])
}

/** A closed path through `points` with each corner rounded by `radius`. */
export function roundedPath(points, radius) {
  const n = points.length
  let d = ''
  for (let i = 0; i < n; i += 1) {
    const [px, py] = points[(i - 1 + n) % n]
    const [cx, cy] = points[i]
    const [nx, ny] = points[(i + 1) % n]
    const lenIn = Math.hypot(cx - px, cy - py)
    const lenOut = Math.hypot(nx - cx, ny - cy)
    const r = Math.min(radius, lenIn / 2, lenOut / 2)
    const a = [cx - ((cx - px) / lenIn) * r, cy - ((cy - py) / lenIn) * r]
    const b = [cx + ((nx - cx) / lenOut) * r, cy + ((ny - cy) / lenOut) * r]
    d += `${i ? ' L' : 'M'} ${round(a[0])} ${round(a[1])} Q ${cx} ${cy} ${round(b[0])} ${round(b[1])}`
  }
  return `${d} Z`
}

/** A five-pointed star centred on (cx, cy). */
export function starPath(cx, cy, outer, inner = outer * 0.42) {
  const points = Array.from({ length: 10 }, (_, i) => {
    const r = i % 2 ? inner : outer
    const a = -Math.PI / 2 + (i * Math.PI) / 5
    return `${round(cx + Math.cos(a) * r)} ${round(cy + Math.sin(a) * r)}`
  })
  return `M ${points.join(' L ')} Z`
}

/** Short radial ticks round a coin's edge (a reeded rim). */
export function reededEdge(cx, cy, r0, r1, count) {
  let d = ''
  for (let i = 0; i < count; i += 1) {
    const a = (i / count) * Math.PI * 2
    const cos = Math.cos(a)
    const sin = Math.sin(a)
    d += `M ${round(cx + cos * r0)} ${round(cy + sin * r0)} L ${round(cx + cos * r1)} ${round(cy + sin * r1)} `
  }
  return d.trim()
}
