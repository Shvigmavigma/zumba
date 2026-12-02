import test from 'node:test'
import assert from 'node:assert/strict'
import { edgeY, iciclePath, icicles, seeded, smoothPath, snowDrifts } from '../src/winter/snowShapes.js'

const numbers = (d) => [...d.matchAll(/-?\d+(?:\.\d+)?/g)].map(Number)
const pairs = (d) => {
  const list = numbers(d)
  return list.reduce((out, value, i) => (i % 2 ? out : [...out, [value, list[i + 1]]]), [])
}

test('the same seed lays the same snow, another seed other snow', () => {
  assert.deepEqual(snowDrifts(600, { seed: 3 }), snowDrifts(600, { seed: 3 }))
  assert.notDeepEqual(snowDrifts(600, { seed: 3 }).drifts.map((d) => d.d), snowDrifts(600, { seed: 4 }).drifts.map((d) => d.d))
  const a = seeded(9)
  const b = seeded(9)
  assert.deepEqual([a(), a(), a()], [b(), b(), b()])
})

test('the edge follows the rounded corners', () => {
  assert.equal(edgeY(0, 400, 20, 30), 20)
  assert.equal(edgeY(20, 400, 20, 30), 0)
  assert.equal(edgeY(200, 400, 20, 30), 0)
  assert.equal(edgeY(400, 400, 20, 30), 30)
  assert.ok(edgeY(5, 400, 20, 30) > edgeY(10, 400, 20, 30))
})

test('snow lies in drifts with gaps, not one slab, and covers a fair share of the edge', () => {
  for (const width of [260, 480, 900, 1400]) {
    const snow = snowDrifts(width, { seed: width, left: 22, right: 22 })
    assert.ok(snow.drifts.length >= 2, `${width}: several drifts`)
    const covered = snow.drifts.reduce((sum, item) => sum + (item.to - item.from), 0)
    assert.ok(covered / width > 0.3 && covered / width < 0.9, `${width}: coverage ${covered / width}`)
    for (let i = 1; i < snow.drifts.length; i += 1) assert.ok(snow.drifts[i].from > snow.drifts[i - 1].to, 'a gap between drifts')
  }
})

test('every drift stays within the box sideways, thin, and hugs the edge even over a corner', () => {
  const width = 500
  const snow = snowDrifts(width, { seed: 11, left: 30, right: 30, coverage: 0.9 })
  assert.ok(snow.rise >= 4 && snow.rise <= 14, `rise ${snow.rise}`)
  for (const drift of snow.drifts) {
    for (const [x, y] of pairs(drift.d)) {
      assert.ok(x >= -3 && x <= width + 3, `x ${x}`)
      // Never further above the edge than the snow is deep: no slab floating
      // over a corner that curves away beneath it.
      assert.ok(y >= edgeY(Math.min(width, Math.max(0, x)), width, 30, 30) - 13, `y ${y} at ${x}`)
    }
  }
})

test('smooth paths go through their points', () => {
  const d = smoothPath([[0, 0], [10, 5], [20, 0]])
  assert.match(d, /^M 0 0 C .+ 10 5 C .+ 20 0$/)
})

test('icicles hang in clusters between the rounded corners, mostly short', () => {
  const list = icicles(1200, { seed: 2, radius: 22, maxLength: 16 })
  assert.ok(list.length > 10)
  assert.ok(list.every((item) => item.x > 22 && item.x < 1178))
  assert.ok(list.every((item) => item.h > 0 && item.h <= 16.8))
  const gaps = list.slice(1).map((item, i) => item.x - list[i].x)
  assert.ok(gaps.some((gap) => gap > 35), 'bare eave between clusters')
  assert.match(iciclePath(list[0]), /^M [\d.]+ 0 C .+ Z$/)
})
