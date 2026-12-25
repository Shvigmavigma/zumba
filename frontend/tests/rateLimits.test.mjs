import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync, readdirSync } from 'node:fs'
import messages from '../src/i18n/pages/rateLimits.js'
import { LIMIT_GROUPS, isValidAmount, limitGroup, parseLimit } from '../src/rateLimits.js'

// The ids the backend gives: <router file>.<handler> under @limiter.limit.
const routers = new URL('../../backend/app/routers/', import.meta.url)
const FIXED = ['app_settings.get_rate_limits', 'app_settings.update_rate_limits']
const ids = readdirSync(routers).filter((file) => file.endsWith('.py')).flatMap((file) => {
  const source = readFileSync(new URL(file, routers), 'utf8')
  const found = [...source.matchAll(/@limiter\.limit\("[^"]+"\)\r?\n(?:@.*\r?\n)*(?:async )?def (\w+)/g)].map((match) => `${file.slice(0, -3)}.${match[1]}`)
  assert.equal(found.length, source.split('@limiter.limit(').length - 1, `every limit in ${file} is found`)
  return found
}).filter((id) => !FIXED.includes(id)).concat('avatar.daily')

test('every limit has a name in both languages, and no name is left over', () => {
  assert.ok(ids.length > 200)
  for (const lang of ['ru', 'en']) {
    const { labels, groups } = messages[lang].rateLimits
    const named = Object.entries(labels).flatMap(([router, names]) => Object.keys(names).map((name) => `${router}.${name}`))
    assert.deepEqual(named.sort(), [...ids].sort(), lang)
    assert.deepEqual(Object.keys(groups).sort(), [...LIMIT_GROUPS].sort(), lang)
  }
})

test('every limit lands in a named group', () => {
  assert.deepEqual(ids.filter((id) => limitGroup(id) === 'other'), [])
  assert.equal(limitGroup('races.upload_acc_results'), 'results')
  assert.equal(limitGroup('teams.upload_team_livery'), 'liveries')
  assert.equal(limitGroup('users.ban_user'), 'moderation')
  assert.equal(limitGroup('unknown.thing'), 'other')
})

test('limits are read and checked', () => {
  assert.deepEqual(parseLimit('5/hour'), { amount: 5, unit: 'hour' })
  assert.deepEqual([1, 10000, 0, 10001, 1.5, ''].map(isValidAmount), [true, true, false, false, false, false])
})
