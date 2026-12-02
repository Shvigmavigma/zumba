// The bundle of curves behind RacingLines (viewBox 1200×520), shared with
// the winter garland so that its wires follow the same lines exactly.

function curve(index) {
  const y = 120 + index * 14
  const bend = 140 + index * 6
  const p0 = [-80, y + 90]
  const c1 = [260, y - bend]
  const c2 = [520, y + bend * 0.9]
  const p1 = [820, y - 20]
  // The second segment is an "S": its first control point mirrors c2 in p1.
  const c3 = [2 * p1[0] - c2[0], 2 * p1[1] - c2[1]]
  const c4 = [1180, y - bend * 0.55]
  const p2 = [1300, y - 10]
  return { y, bend, segments: [[p0, c1, c2, p1], [p1, c3, c4, p2]] }
}

export function racingPaths(count = 14) {
  return Array.from({ length: count }, (_, index) => {
    const { y, bend } = curve(index)
    return {
      d: `M-80 ${y + 90} C 260 ${y - bend}, 520 ${y + bend * 0.9}, 820 ${y - 20} S 1180 ${y - bend * 0.55}, 1300 ${y - 10}`,
      width: 0.6 + index * 0.06,
      opacity: 0.06 + index * 0.022
    }
  })
}

/** The same curves as cubic Bézier segments, for drawing them point by point. */
export function racingCurves(count = 14) {
  return Array.from({ length: count }, (_, index) => ({
    index,
    segments: curve(index).segments,
    width: 0.6 + index * 0.06,
    opacity: 0.06 + index * 0.022
  }))
}

function cubic(p0, p1, p2, p3, t) {
  const u = 1 - t
  return [
    u * u * u * p0[0] + 3 * u * u * t * p1[0] + 3 * u * t * t * p2[0] + t * t * t * p3[0],
    u * u * u * p0[1] + 3 * u * u * t * p1[1] + 3 * u * t * t * p2[1] + t * t * t * p3[1]
  ]
}

/**
 * A curve resampled at even steps along its length: points, the downward
 * normal at each (the side a hanging bulb falls to) and the running length.
 */
export function walkCurve(segments, step = 4) {
  const dense = []
  for (const [p0, p1, p2, p3] of segments) {
    for (let i = dense.length ? 1 : 0; i <= 200; i += 1) dense.push(cubic(p0, p1, p2, p3, i / 200))
  }
  const lengths = [0]
  for (let i = 1; i < dense.length; i += 1) lengths.push(lengths[i - 1] + Math.hypot(dense[i][0] - dense[i - 1][0], dense[i][1] - dense[i - 1][1]))
  const total = lengths.at(-1)
  const points = []
  let j = 0
  for (let s = 0; s <= total; s += step) {
    while (j < lengths.length - 2 && lengths[j + 1] < s) j += 1
    const k = (s - lengths[j]) / Math.max(1e-6, lengths[j + 1] - lengths[j])
    const x = dense[j][0] + (dense[j + 1][0] - dense[j][0]) * k
    const y = dense[j][1] + (dense[j + 1][1] - dense[j][1]) * k
    const tx = dense[j + 1][0] - dense[j][0]
    const ty = dense[j + 1][1] - dense[j][1]
    const l = Math.hypot(tx, ty) || 1
    let nx = -ty / l
    let ny = tx / l
    if (ny < 0) {
      nx = -nx
      ny = -ny
    }
    points.push({ s, x, y, nx, ny })
  }
  return { points, total, step }
}
