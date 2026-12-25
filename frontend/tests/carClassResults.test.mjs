import assert from 'node:assert/strict'
import test from 'node:test'
import { NO_CLASS, carClassResults, hasFinished } from '../src/pages/race/raceClassification.js'

const car_classes = [{ name: 'GT3', cars: ['Ferrari'] }, { name: 'GT4', cars: ['Alpine'] }]
const row = (user_id, car_model, lap_count, finish_ms, extra) => ({ user_id, car_model, lap_count, finish_ms, adjusted_finish_ms: finish_ms, ...extra })
const race = (rows, extra) => ({ game: 'AC', car_classes, results: { rows }, ...extra })
const short = ({ rows }) => rows.map((item) => [item.user_id, item.class_id, item.position, item.gap_ms])

test('places and gaps of an AC race are counted within the class of the car', () => {
  const split = carClassResults(race([
    row(1, 'Ferrari', 20, 1000), row(2, 'Alpine', 18, 1100), row(3, 'Ferrari', 18, 1150),
    row(4, 'Alpine', 18, 1400), row(null, 'ks_guest', 10, 900), row(5, 'Alpine', 18, null, { disqualified: true })
  ]))
  assert.deepEqual(short(split), [[1, 0, 1, 0], [3, 0, 2, null], [2, 1, 1, 0], [4, 1, 2, 300], [5, 1, 3, null], [null, NO_CLASS, 1, 0]])
  assert.deepEqual(split.classes.map((item) => item.class_id), [0, 1, NO_CLASS])
})

test('a crew has the class of the car it entered, whatever the file calls it', () => {
  const crew = { crew_id: 7, car_model: 'ks_alpine', lap_count: 5, finish_ms: 10 }
  assert.equal(carClassResults(race([crew], { crew_entries: [{ id: 7, car_model: 'Alpine' }] })).rows[0].class_id, 1)
})

test('behind a pilot outside the rating the class counts from its new leader', () => {
  const split = carClassResults(race([row(1, 'Alpine', 9, 1000), row(2, 'Alpine', 9, 1200), row(3, 'Alpine', 9, 1250)]), [{ user_id: 1, exclude_from_rer: true }])
  assert.deepEqual(short(split), [[2, 1, 1, 0], [3, 1, 2, 50]])
})

test('races of one class and other games are not split', () => {
  assert.equal(carClassResults(race([], { car_classes: [] })), null)
  assert.equal(carClassResults(race([], { game: 'ACC' })), null)
  assert.equal(carClassResults(null), null)
})

test('a time entered by hand counts without laps, a disqualified car does not', () => {
  assert.equal(hasFinished(row(1, 'Ferrari', 0, 1000)), true)
  assert.equal(hasFinished(row(1, 'Ferrari', 9, null)), false)
  assert.equal(hasFinished(row(1, 'Ferrari', 9, 1000, { disqualified: true })), false)
})
