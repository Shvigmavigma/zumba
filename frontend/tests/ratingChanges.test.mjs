import assert from 'node:assert/strict'
import test from 'node:test'
import { changedRatings } from '../src/ratingChanges.js'

const opened = { sr: 6.5, game_ratings: { ACC: 1200, AC: 1000 } }

test('an untouched form sends no ratings', () => {
  assert.deepEqual(changedRatings({ sr: 6.5, game_ratings: { ACC: 1200, AC: 1000 } }, opened), {})
})

test('only the edited ratings are sent', () => {
  assert.deepEqual(changedRatings({ sr: 0, game_ratings: { ACC: 1200, AC: 1000 } }, opened), { sr: 0 })
  assert.deepEqual(changedRatings({ sr: 6.5, game_ratings: { ACC: 1500, AC: 1000 } }, opened), { game_ratings: { ACC: 1500 } })
})
