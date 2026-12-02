import test from 'node:test'
import assert from 'node:assert/strict'
import { MINI, createMiniTracker } from '../src/pages/race/liveMiniSectors.js'

// Four minis of a quarter lap each; a car is sampled every 500 ms, as the
// server manager sends positions.
const BOUNDS = [0, 0.25, 0.5, 0.75, 1]

// Drives `slot` from `from` (share of the lap, may exceed 1) to `to` at a
// pace given in ms per quarter of the lap, starting at time `start`.
function drive(tracker, slot, { from, to, start, quarterMs, pit = false }) {
  const step = 500
  let t = start
  let s = from
  tracker.update(slot, s % 1, t, { pit })
  while (s < to - 1e-9) {
    const next = Math.min(to, s + 0.25 * step / quarterMs)
    t += (next - s) / 0.25 * quarterMs
    s = next
    tracker.update(slot, s % 1, t, { pit })
  }
  return t
}

const states = tracker => slot => tracker.lap(slot).minis.map(mini => mini?.state ?? null)

test('minis are timed from interpolated line crossings and the first driven are the session best', () => {
  const tracker = createMiniTracker(BOUNDS)
  drive(tracker, 1, { from: 0.01, to: 0.99, start: 0, quarterMs: 10000 })
  const lap = tracker.lap(1)
  assert.equal(lap.minis[0], null, 'the car was first seen inside the first mini')
  assert.deepEqual(lap.minis.slice(1, 3).map(mini => mini.state), [MINI.SESSION, MINI.SESSION])
  assert.ok(Math.abs(lap.minis[1].time - 10000) < 1)
  assert.equal(lap.active, 3)
})

test('crossing the line starts a new lap and keeps the old one as a ghost', () => {
  const tracker = createMiniTracker(BOUNDS)
  const end = drive(tracker, 1, { from: 0.9, to: 1.1, start: 0, quarterMs: 10000 })
  const lap = tracker.lap(1)
  assert.equal(lap.delta, 0)
  assert.deepEqual(lap.minis, [null, null, null, null])
  assert.equal(lap.ghost[3], null, 'the last mini was entered mid-way, so it was not timed')
  assert.ok(end > 0)
})

test('slower than the own best is yellow, between own and session best green, fastest purple', () => {
  const tracker = createMiniTracker()
  tracker.configure({ bounds: BOUNDS, best: [9000, 9000, 9000, 9000] }, [{ slot: 1, miniBest: [10000, 10000, 10000, 10000] }])
  // Mini 1 at 11 s (slower than own 10 s), mini 2 at 9.5 s (own best), mini 3 at 8.5 s (session best).
  let t = drive(tracker, 1, { from: 0.995, to: 1.5, start: 0, quarterMs: 11000 })
  t = drive(tracker, 1, { from: 0.5, to: 0.75, start: t, quarterMs: 9500 })
  drive(tracker, 1, { from: 0.75, to: 1.001, start: t, quarterMs: 8500 })
  assert.deepEqual(states(tracker)(1), [null, null, null, null], 'the line was crossed, the finished lap is the ghost')
  const ghost = tracker.lap(1).ghost.map(mini => mini?.state)
  assert.deepEqual(ghost, [MINI.SLOWER, MINI.SLOWER, MINI.PERSONAL, MINI.SESSION])
})

test('the live delta adds up what was gained and lost against the own best this lap', () => {
  const tracker = createMiniTracker()
  tracker.configure({ bounds: BOUNDS, best: [null, null, null, null] }, [{ slot: 4, miniBest: [10000, 10000, 10000, 10000] }])
  let t = drive(tracker, 4, { from: 0.99, to: 1.25, start: 0, quarterMs: 10500 })
  t = drive(tracker, 4, { from: 1.25, to: 1.5, start: t, quarterMs: 9800 })
  const { delta } = tracker.lap(4)
  assert.ok(Math.abs(delta - 300) < 2, `delta ${delta}`)
})

test('a car put back to the pits or rejoining elsewhere is not timed across the jump', () => {
  const tracker = createMiniTracker(BOUNDS)
  drive(tracker, 2, { from: 0.1, to: 0.4, start: 0, quarterMs: 10000 })
  tracker.update(2, 0.05, 10000)
  tracker.update(2, 0.3, 12000)
  assert.equal(tracker.lap(2).minis[0], null)
  tracker.update(2, 0.9, 12500)
  assert.equal(tracker.lap(2).minis.filter(Boolean).length, 0)
})

test('stretches driven in the pit lane are marked and set no records', () => {
  const tracker = createMiniTracker(BOUNDS)
  drive(tracker, 3, { from: 0.2, to: 0.55, start: 0, quarterMs: 40000, pit: true })
  assert.equal(tracker.lap(3).minis[1].state, MINI.PIT)
  drive(tracker, 5, { from: 0.2, to: 0.55, start: 0, quarterMs: 30000 })
  assert.equal(tracker.lap(5).minis[1].state, MINI.SESSION, 'the pit stretch did not become the session best')
})

test('new bounds from the server start everything over; equal bounds keep the laps', () => {
  const tracker = createMiniTracker()
  tracker.configure({ bounds: BOUNDS, best: [] }, [])
  drive(tracker, 1, { from: 0.1, to: 0.6, start: 0, quarterMs: 10000 })
  tracker.configure({ bounds: [...BOUNDS], best: [] }, [])
  assert.ok(tracker.lap(1).minis[1])
  tracker.configure({ bounds: [0, 0.5, 1], best: [] }, [])
  assert.equal(tracker.size, 2)
  assert.deepEqual(tracker.lap(1).minis, [null, null])
})

test('without usable bounds nothing is tracked', () => {
  const tracker = createMiniTracker([0, 0.5, 0.4, 1])
  assert.equal(tracker.size, 0)
  assert.equal(tracker.update(1, 0.2, 100), false)
})
