import assert from 'node:assert/strict'
import { test } from 'node:test'
import { liveryForCar, liveryIssue, liveryValue } from '../src/livery.js'
import { crewErrorKey } from '../src/crewErrors.js'

test('an empty livery is sent as nothing, a name as it is typed', () => {
  assert.equal(liveryValue('   '), null)
  assert.equal(liveryValue(' 00_My  Skin '), '00_My  Skin')
  assert.equal(liveryIssue(''), '')
  assert.equal(liveryIssue('Красная линия #46'), '')
})

test('a path or a name Windows does not allow is refused', () => {
  for (const value of ['skins\\my', 'a/b', 'a;b', 'a"b', '..', 'a\tb']) assert.equal(liveryIssue(value), 'invalid')
  assert.equal(liveryIssue('x'.repeat(160)), '')
  assert.equal(liveryIssue('x'.repeat(161)), 'tooLong')
})

test('the saved livery goes and comes back with its car', () => {
  assert.equal(liveryForCar('old', 'old', false), '')
  assert.equal(liveryForCar('', 'old', true), 'old')
  assert.equal(liveryForCar('typed', 'old', false), 'typed')
  assert.equal(liveryForCar('typed', 'old', true), 'typed')
})

test('the server message about a livery is translated', () => {
  assert.equal(crewErrorKey('Value error, Livery must be the name of a skin folder'), 'crews.errors.livery')
})
