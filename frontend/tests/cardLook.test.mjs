import test from 'node:test'
import assert from 'node:assert/strict'
import { RANK_LOOK, cardLooks, pilotTitle, titleGame, validCardLook, withCardLook } from '../src/pilotTitle.js'

const pilot = {
  pilot_roles: [
    { id: 4, name: 'Steward' },
    { id: 7, name: 'Победитель SPA 4H 2026' },
    { id: 9, name: 'Победитель BMRL CHAMPIONSHIP 1' }
  ]
}

test('a pilot chooses between every title and the current rank', () => {
  assert.deepEqual(cardLooks(pilot).map((item) => item.look), ['role:9', 'role:7', RANK_LOOK])
  assert.deepEqual(cardLooks({ pilot_roles: [{ id: 4, name: 'Steward' }] }), [])
  assert.deepEqual(cardLooks(null), [])
})

test('the choice decides the title shown', () => {
  assert.equal(pilotTitle(pilot).finish, 'season')
  assert.equal(pilotTitle(withCardLook(pilot, null)).finish, 'season')
  assert.equal(pilotTitle(withCardLook(pilot, 'role:7')).finish, 'endurance')
  assert.equal(pilotTitle(withCardLook(pilot, 'role:9')).finish, 'season')
  assert.equal(pilotTitle(withCardLook(pilot, RANK_LOOK)), null)
})

test('in one simulator only the title won in it shows', () => {
  for (const look of [null, 'role:7', 'role:9']) {
    const shown = withCardLook(pilot, look)
    assert.equal(pilotTitle(shown, 'ACC').finish, 'season')
    assert.equal(pilotTitle(shown, 'AC').finish, 'endurance')
    assert.equal(pilotTitle(shown, 'LMU'), null)
    assert.equal(pilotTitle(shown, 'iRacing'), null)
  }
  assert.equal(pilotTitle(withCardLook(pilot, 'role:7'), 'all').finish, 'endurance')
  assert.equal(pilotTitle(withCardLook(pilot, RANK_LOOK), 'ACC'), null)
  assert.equal(pilotTitle(withCardLook(pilot, RANK_LOOK), 'AC'), null)
})

test('an administrator can give a title another simulator', () => {
  const lmu = { pilot_roles: [{ id: 1, name: 'Победитель BMRL CHAMPIONSHIP 2', game: 'LMU' }] }
  assert.equal(pilotTitle(lmu, 'LMU').finish, 'season')
  assert.equal(pilotTitle(lmu, 'ACC'), null)
  assert.equal(titleGame(lmu.pilot_roles[0]), 'LMU')
  assert.equal(titleGame({ name: 'Победитель BMRL CHAMPIONSHIP 2', game: null }), 'ACC')
  assert.equal(titleGame({ name: 'Победитель SPA 4H 2026' }), 'AC')
  assert.equal(titleGame({ name: 'Steward', game: 'AC' }), null)
  assert.equal(titleGame({ name: '' }), null)
})

test('a role that is not a title, or is gone, is no choice', () => {
  assert.equal(pilotTitle(withCardLook(pilot, 'role:4')).finish, 'season')
  assert.equal(validCardLook(pilot, 'role:4'), null)
  assert.equal(validCardLook(pilot, 'role:55'), null)
  assert.equal(validCardLook(pilot, 'gold'), null)
  assert.equal(validCardLook(pilot, 'role:7'), 'role:7')
  assert.equal(validCardLook(pilot, RANK_LOOK), RANK_LOOK)
})

test('two titles of the same kind stay apart', () => {
  const twice = { pilot_roles: [{ id: 1, name: 'Победитель BMRL CHAMPIONSHIP 1' }, { id: 2, name: 'Победитель BMRL CHAMPIONSHIP 2' }] }
  assert.equal(pilotTitle(withCardLook(twice, 'role:2')).event, 'BMRL CHAMPIONSHIP 2')
})
