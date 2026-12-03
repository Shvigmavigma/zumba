import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { octagon, reededEdge, roundedPath, starPath } from '../src/medals/shapes.js'
import { MEDAL_CODES } from '../src/medals/catalog.js'
import messages from '../src/i18n/pages/medals.js'

// The codes the backend accepts (MedalCode in app/models.py).
const models = readFileSync(new URL('../../backend/app/models.py', import.meta.url), 'utf8')
const block = models.match(/class MedalCode\(StrEnum\):([\s\S]*?)\r?\nclass /)[1]
const backendCodes = [...block.matchAll(/^\s+\w+ = "(\w+)"/gm)].map((match) => match[1])

test('every medal the backend accepts has artwork and a name in both languages', () => {
  assert.ok(backendCodes.length >= 2)
  assert.deepEqual([...MEDAL_CODES].sort(), [...backendCodes].sort())
  for (const lang of ['ru', 'en']) {
    for (const code of MEDAL_CODES) assert.ok(messages[lang].medals.names[code], `${lang} name for ${code}`)
  }
})

test('the plate is an octagon that insets evenly on every side', () => {
  const plate = octagon(20, 128, 180, 276, 28)
  assert.equal(plate.length, 8)
  assert.deepEqual(plate[0], [48, 128])
  assert.deepEqual(plate[2], [180, 156])
  const face = octagon(20, 128, 180, 276, 28, 8)
  assert.deepEqual(face[0], [51.31, 136])
  assert.deepEqual(face[2], [172, 159.31])
  // Mirror-symmetric about the plate's vertical axis.
  for (const [x, y] of face) assert.ok(face.some(([mx, my]) => Math.abs(mx - (200 - x)) < 0.02 && my === y))
})

test('rounded corners, stars and reeds are well-formed paths', () => {
  const path = roundedPath(octagon(20, 128, 180, 276, 28), 5)
  assert.match(path, /^M /)
  assert.match(path, / Z$/)
  assert.equal(path.match(/ Q /g).length, 8)
  assert.equal(starPath(100, 100, 5).match(/L/g).length, 9)
  assert.equal(reededEdge(100, 198, 74.8, 77.4, 120).match(/M /g).length, 120)
})
