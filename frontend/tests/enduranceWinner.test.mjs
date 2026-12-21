import test from 'node:test'
import assert from 'node:assert/strict'
import { enduranceTitleRole } from '../src/enduranceWinner.js'
import { isTitleFinish, pilotTitle } from '../src/pilotTitle.js'

const pilotWith = (...names) => ({ pilot_roles: names.map((name, index) => ({ id: index + 1, name })) })

test('the endurance title is read from the winner role, however it is typed', () => {
  for (const name of ['Победитель SPA 4H 2026', 'Победитель SPA 4H', 'SPA 4H Winner', 'Победитель Спа 4Н', 'Победитель SPA 4 часа', 'Победитель Endurance SPA 4 H 2026']) {
    assert.equal(enduranceTitleRole(pilotWith('Steward', name))?.name, name, name)
  }
})

test('other roles do not give the title', () => {
  for (const name of ['SPA 4H 2026', 'Участник SPA 4H', 'Победитель SPA', 'Победитель SPA 24H', 'Победитель Spartak 4H', 'Победитель SPA 4H 2027', 'Победитель Nascar', 'Победитель BMRL CHAMPIONSHIP 1']) {
    assert.equal(enduranceTitleRole(pilotWith(name)), null, name)
  }
  for (const pilot of [null, {}, { pilot_roles: [] }, { pilot_roles: [null, { id: 1 }] }]) assert.equal(enduranceTitleRole(pilot), null)
})

test('the season title comes before the race title', () => {
  assert.deepEqual(pilotTitle(pilotWith('Победитель SPA 4H 2026')), { finish: 'endurance', event: 'SPA 4H 2026' })
  assert.deepEqual(pilotTitle(pilotWith('Победитель SPA 4H 2026', 'Победитель BMRL CHAMPIONSHIP 1')), { finish: 'season', event: 'BMRL CHAMPIONSHIP 1' })
  assert.equal(pilotTitle(pilotWith('Steward')), null)
  assert.ok(isTitleFinish('endurance') && isTitleFinish('season') && !isTitleFinish('champ'))
})
