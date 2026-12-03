import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { MEDAL_BOXES, MEDAL_CODES } from '../src/medals/catalog.js'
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

test('picture medals have a box that fits a medal, and a picture file', () => {
  const catalog = readFileSync(new URL('../src/medals/catalog.js', import.meta.url), 'utf8')
  for (const [code, box] of Object.entries(MEDAL_BOXES)) {
    assert.ok(MEDAL_CODES.includes(code), `${code} is a medal`)
    assert.ok(box.ratio > 0.4 && box.ratio < 1, `${code}: a medal on its ribbon is taller than wide`)
    assert.ok(box.body > 0 && box.body < 1, `${code}: the medal starts inside the picture`)
    const file = catalog.match(new RegExp(`${code}: picture\\('${code}', \\(\\) => import\\('\\./(pictures/[\\w.-]+)'\\)`))
    assert.ok(file, `${code} loads its picture`)
    assert.ok(readFileSync(new URL(`../src/medals/${file[1]}`, import.meta.url)).length > 1000, `${file[1]} is there`)
  }
})
