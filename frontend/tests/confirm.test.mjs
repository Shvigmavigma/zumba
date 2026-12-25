import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync, readdirSync } from 'node:fs'
import { answerConfirm, askConfirm, pendingConfirm } from '../src/ui/confirm.js'

test('the answer reaches the one who asked, and a new question drops the old one', async () => {
  const first = askConfirm('first')
  const second = askConfirm('second')
  assert.equal(await first, false)
  assert.equal(pendingConfirm.value.message, 'second')
  answerConfirm(true)
  assert.equal(await second, true)
  assert.equal(pendingConfirm.value, null)
  answerConfirm(false)
})

// The browser can mute its own dialogs for good; then confirm() is always "no".
test('no page uses the dialogs of the browser, and every question is awaited', () => {
  const root = new URL('../src/', import.meta.url)
  for (const file of readdirSync(root, { recursive: true }).filter((name) => /\.(vue|js)$/.test(name))) {
    const source = readFileSync(new URL(file.replaceAll('\\', '/'), root), 'utf8')
    assert.doesNotMatch(source, /window\.(confirm|alert|prompt)\(|(?<![\w.$])(confirm|alert|prompt)\(/, file)
    if (file.endsWith('.vue')) assert.doesNotMatch(source, /(?<!await )askConfirm\(/, file)
  }
})
