import assert from 'node:assert/strict'
import test from 'node:test'
import { classOutcome, classifiedByClass, hasClasses, isClassified } from '../src/pages/race/raceClassification.js'

const row = (user_id, class_id, position, extra) => ({ user_id, class_id, position, lap_count: 20, laps_down: 0, gap_ms: 0, finish_ms: 1000, ...extra })
const unknown = { user_id: null, class_id: null, position: null, lap_count: 9, finish_ms: 900, unrated_reason: 'unknown_class' }

test('classes are recognised by the list, also an empty one, whatever the format', () => {
  assert.equal(hasClasses({ format: 'acsm', classes: [] }), true)
  assert.equal(hasClasses({ format: 'acsm' }), false)
  assert.equal(hasClasses([]), false)
  assert.equal(hasClasses(null), false)
})

test('a car of no class keeps its row at the end without a place, a win or a podium', () => {
  const rows = [row(1, 1, 1), row(2, 2, 1), unknown]
  assert.deepEqual(classifiedByClass(rows), rows)
  assert.equal(isClassified(unknown), false)
  assert.equal(isClassified(rows[1]), true)
})

test('a time entered by hand counts without laps, an estimated one and a disqualified car do not', () => {
  assert.equal(classOutcome(row(1, 1, 1, { lap_count: 0 })), 'classified')
  assert.equal(classOutcome(row(1, 1, 1, { lap_count: 0, time_estimated: true })), 'noLaps')
  assert.equal(classOutcome(row(1, 1, 1, { disqualified: true })), 'dq')
})
