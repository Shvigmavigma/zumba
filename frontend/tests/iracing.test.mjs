import assert from 'node:assert/strict'
import test from 'node:test'
import iracingMessages from '../src/i18n/pages/iracing.js'
import { iracingBlockedPilots, iracingEntryBlock, iracingErrorKey, iracingIdIsValid, iracingIdState } from '../src/iracing.js'
import { changedProfileFields } from '../src/profileChanges.js'

const race = { game: 'iRacing', championship_id: null }

test('an ID is up to 12 digits without a leading zero, or nothing', () => {
  for (const value of ['', ' 1234567 ', '123456789012']) assert.equal(iracingIdIsValid(value), true, value)
  for (const value of ['0123', '12a', '1234567890123', '-5']) assert.equal(iracingIdIsValid(value), false, value)
})

test('the confirmed ID stays valid while a change or a removal waits', () => {
  const user = (confirmed, changes) => ({ iracing_id: confirmed, pending_profile_changes: changes })
  assert.equal(iracingIdState(user(null, null)).status, 'empty')
  assert.equal(iracingIdState(user(null, { iracing_id: '222' })).status, 'pending')
  assert.deepEqual([iracingIdState(user('111', { iracing_id: '222' })).status, iracingIdState(user('111', { iracing_id: '222' })).pending], ['confirmed', '222'])
  assert.equal(iracingIdState(user('111', { iracing_id: null })).removing, true)
  assert.equal(iracingIdState(user('111', { nickname: 'New' })).removing, false)
})

test('a refusal is shown until the number is sent again or approved', () => {
  const last_rejection = { request_type: 'profile', reason: 'Wrong number', request_snapshot: { iracing_id: '222' } }
  assert.deepEqual([iracingIdState({ iracing_id: null, last_rejection }).status, iracingIdState({ iracing_id: null, last_rejection }).reason], ['rejected', 'Wrong number'])
  assert.equal(iracingIdState({ iracing_id: '222', last_rejection }).rejected, '')
  assert.equal(iracingIdState({ iracing_id: null, last_rejection, pending_profile_changes: { iracing_id: '222' } }).status, 'pending')
})

test('only standalone iRacing races ask for the ID', () => {
  const none = { iracing_id: null }
  assert.equal(iracingEntryBlock(race, none), 'required')
  assert.equal(iracingEntryBlock(race, { iracing_id: null, pending_profile_changes: { iracing_id: '222' } }), 'pending')
  assert.equal(iracingEntryBlock(race, { iracing_id: '111', pending_profile_changes: { iracing_id: '222' } }), '')
  assert.equal(iracingEntryBlock({ ...race, championship_id: 4 }, none), '')
  assert.equal(iracingEntryBlock({ ...race, game: 'ACC' }, none), '')
  assert.equal(iracingEntryBlock(race, {}), '')
})

test('the ID is sent for review like the other moderated fields', () => {
  assert.deepEqual(changedProfileFields({ iracing_id: '' }, { iracing_id: null }), {})
  assert.deepEqual(changedProfileFields({ iracing_id: '222' }, { iracing_id: '111' }), { iracing_id: '222' })
  assert.deepEqual(changedProfileFields({ iracing_id: '' }, { iracing_id: null, pending_profile_changes: { iracing_id: '222' } }), { iracing_id: null })
})

test('crew errors name the pilots', () => {
  const names = { 1: 'Mark', 2: 'Lina' }
  const error = { code: 'iracing_id_required', params: { missing_user_ids: [1], pending_user_ids: [2] } }
  assert.deepEqual(iracingBlockedPilots(error, (id) => names[id]), { missing: 'Mark', pending: 'Lina' })
  assert.equal(iracingBlockedPilots({ code: 'other' }, () => ''), null)
})

test('both languages have the same iRacing copy with the same parameters', () => {
  const flat = (tree, path = '') => Object.entries(tree).flatMap(([key, value]) => (typeof value === 'object' ? flat(value, `${path}${key}.`) : [`${path}${key} ${(value.match(/\{\w+\}/g) || []).sort().join('')}`]))
  assert.deepEqual(flat(iracingMessages.ru), flat(iracingMessages.en))
  assert.equal(iracingErrorKey('iracing_id_taken'), 'iracing.errors.iracing_id_taken')
  assert.equal(iracingErrorKey('constructor'), null)
})
