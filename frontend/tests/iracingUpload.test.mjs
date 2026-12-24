import assert from 'node:assert/strict'
import test from 'node:test'
import { LEAVE_OUT, crewQuestions, linksPayload, otherIracingId, previewGap, refusedDriver, unknownDrivers } from '../src/pages/race/iracingUpload.js'

const rows = [
  { row_id: -1, class_id: 1, position: 1, lap_count: 88, finish_ms: 1000, crew: { id: 7 }, drivers: [{ cust_id: 11, user: { id: 1 } }] },
  { row_id: -2, class_id: 1, position: 2, lap_count: 88, finish_ms: 1500, crew: null, drivers: [{ cust_id: 22, name: 'Guest', user: null }] },
  { row_id: -3, class_id: 1, position: 3, lap_count: 86, finish_ms: 1400, crew: { id: 9 }, drivers: [{ cust_id: 33, user: { id: 3 } }] }
]

test('only drivers without an account are asked about', () => {
  assert.deepEqual(unknownDrivers({ rows }).map((driver) => driver.custId), [22])
})

test('a crew race asks about cars without a crew, doubtful ones and those answered', () => {
  const preview = { is_crew_event: true, rows, warnings: [{ code: 'crew_conflict', params: { row_id: -3, crew_ids: [9, 7] } }] }
  assert.deepEqual(crewQuestions(preview).map(({ row, answered }) => [row.row_id, answered]), [[-2, false], [-3, true]])
  assert.deepEqual(crewQuestions(preview, { '-2': LEAVE_OUT }).map(({ answered }) => answered), [true, true])
  assert.deepEqual(crewQuestions({ ...preview, is_crew_event: false }), [])
})

test('links leave out drivers without a profile and refused pilots, and say which cars are no crew', () => {
  assert.deepEqual(linksPayload({ 22: '5', 33: LEAVE_OUT, 44: '6', 55: '' }, { '-2': LEAVE_OUT, '-3': '9', '-4': '' }, { 44: 'taken' }), {
    pilots: [{ cust_id: 22, user_id: 5, race_only: false }],
    crews: [{ row_id: -2, crew_id: null }, { row_id: -3, crew_id: 9 }]
  })
})

test('a pilot with another iRacing ID is linked for this race only', () => {
  const candidates = [{ user_id: 5, iracing_id: '777777' }, { user_id: 6, iracing_id: '33' }, { user_id: 7, iracing_id: null }]
  assert.deepEqual(linksPayload({ 22: '5', 33: '6', 44: '7' }, {}, {}, candidates).pilots.map((link) => link.race_only), [true, false, false])
  assert.equal(otherIracingId(candidates[0], 22), '777777')
  assert.equal(otherIracingId(undefined, 22), null)
})

test('a refused link is traced to its driver', () => {
  assert.equal(refusedDriver({ code: 'iracing_link_conflict', params: { cust_id: 22 } }, {}), 22)
  assert.equal(refusedDriver({ code: 'iracing_pilot_twice', params: { cust_id: 22 } }, {}), 22)
  assert.equal(refusedDriver({ code: 'iracing_link_not_registered', params: { user_id: 5 } }, { 22: '5' }), '22')
  assert.equal(refusedDriver({ code: 'iracing_invalid_json', params: {} }, {}), null)
})

test('gaps are counted from the class leader, in laps for lapped cars', () => {
  assert.deepEqual(rows.map((row) => previewGap(row, rows)), [{ kind: 'time', ms: 1000 }, { kind: 'gap', ms: 500 }, { kind: 'laps', laps: 2 }])
  assert.equal(previewGap({ ...rows[1], disqualified: true }, rows).kind, 'dq')
  assert.equal(previewGap({ ...rows[1], lap_count: 0 }, rows).kind, 'noLaps')
})
