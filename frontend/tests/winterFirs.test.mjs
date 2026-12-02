import test from 'node:test'
import assert from 'node:assert/strict'
import { fir, forest } from '../src/winter/firs.js'

const coords = (d) => {
  const list = [...d.matchAll(/-?\d+(?:\.\d+)?/g)].map(Number)
  return list.reduce((out, value, i) => (i % 2 ? out : [...out, [value, list[i + 1]]]), [])
}

test('a fir is the same for the same seed, whorls widening downwards', () => {
  const a = fir({ x: 100, base: 0, height: 60, seed: 5 })
  assert.deepEqual(a.tiers.map((t) => t.d), fir({ x: 100, base: 0, height: 60, seed: 5 }).tiers.map((t) => t.d))
  assert.ok(a.tiers.length >= 4 && a.tiers.length <= 8)
  for (let i = 1; i < a.tiers.length; i += 1) assert.ok(a.tiers[i].half > a.tiers[i - 1].half * 0.95)
})

test('a fir and its snow stay within its own height and width', () => {
  const tree = fir({ x: 200, base: 0, height: 60, seed: 9 })
  for (const tier of tree.tiers) {
    for (const [x, y] of [...coords(tier.d), ...coords(tier.snow)]) {
      assert.ok(x > 200 - 30 && x < 200 + 30, `x ${x}`)
      assert.ok(y >= -61 && y <= 2, `y ${y}`)
    }
  }
})

test('the wood stands clear of the rounded corners and rises towards them', () => {
  const wood = forest(1300, { radius: 30 })
  const all = [...wood.far, ...wood.back, ...wood.front]
  assert.ok(wood.front.length >= 8)
  assert.ok(all.every((tree) => tree.crown[0] > 30 && tree.crown[0] < 1270))
  // The tallest fir of each clump is the one nearest its corner side.
  const [left, right] = wood.dressed
  assert.equal(wood.dressed.length, 2)
  assert.ok(left.crown[0] < 400 && right.crown[0] > 900)
  const leftFront = wood.front.filter((tree) => tree.clump === 0)
  assert.ok(leftFront[0].h > leftFront.at(-1).h)
  const narrow = forest(400, { radius: 30 })
  assert.equal(narrow.clumps.length, 1)
  assert.equal(narrow.dressed.length, 1)
})
