import assert from 'node:assert/strict'
import test from 'node:test'
import { classifiedByClass, iracingOutcome, isIracingFile } from '../src/pages/race/raceClassification.js'
import { longTimeLabel } from '../src/pages/race/raceTime.js'

const row = (user_id, class_id, position, extra) => ({ user_id, class_id, position, lap_count: 80, laps_down: 0, gap_ms: 0, adjusted_finish_ms: 1000, ...extra })

test('places are counted within each class and pilots who did not take part have none', () => {
  const rows = [
    row(1, 10, 1), row(2, 10, 2, { gap_ms: 500, adjusted_finish_ms: 1500 }),
    row(3, 20, 1), row(4, 20, 2, { laps_down: 2, gap_ms: null }),
    { user_id: 5, class_id: null, position: null, status: 'missing' }
  ]
  assert.deepEqual(classifiedByClass(rows), rows)
})

test('without a pilot outside the rating the class counts from its new leader', () => {
  const rows = [
    row(1, 10, 1, { exclude_from_rer: true }),
    row(2, 10, 2, { laps_down: 1, gap_ms: null, adjusted_finish_ms: 1500 }),
    row(3, 10, 3, { laps_down: 1, gap_ms: null, adjusted_finish_ms: 1800 }),
    row(4, 10, 4, { laps_down: 3, gap_ms: null }),
    row(5, 10, 5, { laps_down: null, gap_ms: null, disqualified: true }),
    row(6, 20, 1)
  ]
  assert.deepEqual(classifiedByClass(rows).map((item) => [item.user_id, item.position, item.laps_down, item.gap_ms]), [
    [2, 1, 0, 0], [3, 2, 0, 300], [4, 3, 2, null], [5, 4, null, null], [6, 1, 0, 0]
  ])
})

test('a race longer than an hour shows its hours', () => {
  assert.equal(longTimeLabel(8448000), '2:20:48.000')
  assert.equal(longTimeLabel(3600000), '1:00:00.000')
  assert.equal(longTimeLabel(3599999), '59:59.999')
  assert.equal(longTimeLabel(null), '-')
})

test('an outcome comes from the status, the disqualification and the laps', () => {
  assert.equal(iracingOutcome({ status: 'missing' }), 'missing')
  assert.equal(iracingOutcome({ disqualified: true, lap_count: 40 }), 'dq')
  assert.equal(iracingOutcome({ lap_count: 0 }), 'noLaps')
  assert.equal(iracingOutcome({ lap_count: 3 }), 'classified')
  assert.equal(isIracingFile({ format: 'iracing_crew' }), true)
  assert.equal(isIracingFile([]), false)
})
