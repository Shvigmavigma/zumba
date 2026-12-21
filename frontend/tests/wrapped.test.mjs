import test from 'node:test'
import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import { describe } from '../scripts/pages.mjs'
import { wrapped } from '../scripts/wrapped.mjs'
import { scenes } from '../src/pages/wrapped/flat/looks.js'

const users = [1, 2, 3].map(id => ({
  id, status: 'active', nickname: 'Pilot ' + id, pilot_number: id, login: 'private@example.test'
}))
const row = (id, patch = {}) => ({
  user_id: id, position: id, finish_ms: 100000 + id * 100, lap_count: 2,
  login: 'do not export', car_model: 0, ...patch
})
const race = (id, rows, patch = {}) => ({
  id, game: 'ACC', name: 'Race ' + id, track: 'Imola', status: 'finished',
  datetime_start: '2026-03-0' + id + 'T16:00:00Z', results: { rows }, ...patch
})
const build = (races, options = {}) => wrapped({ year: 2026, users, races, ...options })

test('public names replace nicknames across stories, rivals and league results', () => {
  const result = build([1, 2, 3].map(id => race(id, [row(1), row(2)])), {
    users: [{ ...users[0], first_name: ' Victor ', last_name: ' Rezov ' }, { ...users[1], first_name: 'private@example.test' }]
  })
  assert.equal(result.stories[0].pilot.name, 'Victor Rezov')
  assert.equal(result.stories[1].rival.pilot.name, 'Victor Rezov')
  assert.equal(result.league.pilots[1].name, 'BMRL #2')
  assert.doesNotMatch(JSON.stringify(result), /private|Pilot [12]/)
})

test('MSK boundaries, finished protocol, deduplication and active public IDs only', () => {
  const rows = [row(1), row(1), row(2), row(3), row(4)]
  const result = build([
    race(1, rows, { datetime_start: '2025-12-31T21:00:00Z' }),
    race(2, rows, { datetime_start: '2026-12-31T21:00:00Z' }),
    race(3, rows, { status: 'registration_open' }),
    race(4, [row(1, { status: 'missing' }), row(2, { lap_count: 0 })])
  ], { users: [users[0], users[1], { ...users[2], status: 'banned' }], exclude: [2] })
  assert.equal(result.stories.length, 1)
  assert.equal(result.league.laps, 2)
  assert.equal(result.league.largest.race.date, '2026-01-01')
  assert.doesNotMatch(JSON.stringify(result), /private|do not export|Pilot [234]/)
})

test('short story preserves the driver, omits unsupported distance, handles legacy rows and DNF', () => {
  const { stories: [s] } = build([race(1, [], {
    track: 'New layout', results: [row(1, { finish_ms: null, qualification_position: 1 })]
  })], { carIds: { Porsche: 0 } })
  assert.equal(s.short, true)
  assert.equal(s.title.key, 'spark')
  assert.equal(s.km, null)
  assert.equal(s.car.name, 'Porsche')
  assert.equal(s.best, null)
  assert.equal(s.wins, 0)
  assert.equal(s.rival, null)
})

test('only consecutive classified same-lap finishers compete for photo finishes after penalties', () => {
  const { league } = build([
    race(1, [row(3, { lap_count: 1 }), row(2), row(1, { adjusted_finish_ms: 100180 })]),
    race(2, [row(1), row(3)]),
    race(3, [row(1), row(2, { status: 'dnf' })])
  ])
  assert.deepEqual(league.close.map(p => p.gap), [20])
  assert.equal(league.pilots[0].wins, 3)
  assert.equal(league.largest.count, 3)
})

test('stable chronology, common finishes, most frequent simulator and award priority', () => {
  const races = [3, 1, 2].map(n => race(n, [
    row(1, { qualification_position: 1, rating_new: 1000 + n, rating_old: 999 + n }),
    row(2), ...(n === 1 ? [] : [row(3)])
  ], n === 2 ? { game: 'AC' } : {}))
  const { stories: [s] } = build(races)
  assert.equal(s.short, false)
  assert.equal(s.km, 29)
  assert.equal(s.title.key, 'pole')
  assert.deepEqual(s.trend, { game: 'ACC', ratings: [1000, 1001, 1003] })
  assert.equal(s.rival.pilot.id, 2)
  assert.equal(s.rival.meetings, 3)
  assert.equal(s.rival.ahead, 3)
  assert.equal(s.best.race.name, 'Race 2')
  assert.deepEqual(build(races), build([...races].reverse()))
})

test('the rival is the closest finisher among frequent opponents, then the most even one', () => {
  // Each array holds one opponent's positions by race; pilot 1 always finishes tenth.
  const rival = (...opponents) => {
    const count = Math.max(...opponents.map(p => p.length))
    const races = [...Array(count).keys()].map(i => race(i + 1, [row(1, { position: 10 }),
      ...opponents.flatMap((p, n) => p[i] ? [row(n + 2, { position: p[i] })] : [])]))
    const ids = [1, ...opponents.map((_, n) => n + 2)]
    return build(races, { users: ids.map(id => ({ ...users[0], id, pilot_number: id })) }).stories[0].rival
  }
  // Closer beats more frequent.
  assert.deepEqual(rival([1, 1, 1, 1], [9, 11, 9]), { pilot: { id: 3, name: 'BMRL #3', number: 3 }, meetings: 3, ahead: 1, spread: 3 })
  // Two shared finishes are not enough while somebody has three.
  assert.equal(rival([1, 1, 1], [9, 11]).pilot.id, 2)
  // Less than half of the most frequent opponent's finishes is not enough either.
  assert.equal(rival([1, 1, 1, 1, 1, 1, 1], [9, 11, 9]).pilot.id, 2)
  assert.equal(rival([1, 1, 1, 1, 1, 1], [9, 11, 9]).pilot.id, 3)
  // Equally close: the more even score wins.
  assert.equal(rival([9, 9, 9, 9], [9, 11, 9, 11]).pilot.id, 3)
  // A one-sided score gives way to a fair one, where the loser won at least a third...
  assert.equal(rival([9, 9, 9], [8, 8, 12]).pilot.id, 3)
  assert.equal(rival([9, 9, 9, 9], [8, 8, 8, 12]).pilot.id, 2)
  // ...unless the fair opponent finished more than three places farther away.
  assert.equal(rival([9, 9, 9], [6, 6, 14]).pilot.id, 3)
  assert.equal(rival([9, 9, 9], [6, 5, 14]).pilot.id, 2)
  // Nobody has three: two are enough, one is not.
  assert.equal(rival([1, 1], [0, 9, 11]).pilot.id, 3)
  assert.equal(rival([1], [0, 9], [0, 0, 9]), null)
})

test('titles need their own evidence, in order, and the schedule gives none', () => {
  // One row of pilot 1 per race; the rival in second place shares the lap count.
  const title = (rows, other = () => []) => build(rows.map((patch, i) =>
    race(i + 1, [row(1, { position: 11, ...patch }), ...other(i)]))).stories.find(s => s.pilot.id === 1).title
  const times = (n, patch = i => ({ position: 11 + (i % 2) * 7 })) => [...Array(n).keys()].map(patch)

  // Every race of this league starts at 19:00.
  assert.deepEqual(title(times(4)), { key: 'racer', value: 4 })
  assert.deepEqual(title(times(4, i => ({ position: 11 + (i % 2) * 6 }))), { key: 'steady', value: 6 })
  assert.equal(title(times(3, () => ({}))).key, 'racer')
  assert.deepEqual(title(times(4, i => ({ position: 11 + (i % 2) * 7, car_model: 'Car ' + i }))), { key: 'cars', value: 4 })
  assert.equal(title(times(4, i => ({ position: 11 + (i % 2) * 7, car_model: 'Car ' + i % 3 }))).key, 'racer')

  const rated = gain => times(3, i => ({ rating_old: 1000, rating_new: i === 2 ? 1000 + gain : 1000 }))
  assert.deepEqual(title(rated(1000)), { key: 'rise', value: 1000 })
  assert.equal(title(rated(999)).key, 'racer')

  // Neighbours on the same lap, less than a second apart, twice.
  const near = (gap, patch = {}) => i => [row(2, { position: 12, finish_ms: 100100 + (i < 2 ? gap : 5000), ...patch })]
  assert.deepEqual(title(times(3, () => ({})), near(999)), { key: 'duel', value: 2 })
  assert.equal(title(times(3, () => ({})), near(1000)).key, 'racer')
  assert.equal(title(times(3, () => ({})), near(10, { lap_count: 1 })).key, 'racer')
  assert.equal(title(times(3, () => ({})), near(10, { position: 13 })).key, 'racer')

  // The fastest lap counts wherever the pilot finished, and beats the duel.
  const laps = i => [row(2, { position: 12, best_lap_ms: i < 2 ? 90001 : 89999 })]
  assert.deepEqual(title(times(3, () => ({ best_lap_ms: 90000 })), laps), { key: 'fastlap', value: 2 })
  assert.equal(title(times(3, () => ({ best_lap_ms: 0 })), () => []).key, 'racer')

  assert.equal(title([{ qualification_position: 21 }, {}, {}]).key, 'comeback')
})

test('a crew race gives its place to every driver who drove, and never makes crewmates rivals', () => {
  const four = [1, 2, 3, 4].map(id => ({ ...users[0], id, pilot_number: id }))
  const crew = (id, position, drivers) => ({
    crew_id: id, position, finish_ms: 100000 + position * 10, lap_count: 9, best_lap_ms: 1, car_model: 'GT ' + id,
    drivers: drivers.map(([user_id, laps]) => ({ user_id, laps, login: 'private@example.test', best_lap_ms: null, rating_old: 1000, rating_new: 1100 }))
  })
  const { stories, league } = build([1, 2, 3].map(id => race(id, [crew(1, 1, [[1, 4], [2, 5]]), crew(2, 2, [[3, 9], [4, 0]])])), { users: four })
  const by = id => stories.find(s => s.pilot.id === id)
  assert.deepEqual([by(1).wins, by(2).wins, by(3).wins, by(3).podiums], [3, 3, 0, 3])
  assert.deepEqual([by(1).laps, by(2).laps, by(3).laps], [12, 15, 27])
  assert.equal(by(4), undefined)
  assert.equal(by(1).car.name, 'GT 1')
  assert.deepEqual(by(1).trend.ratings, [1000, 1100, 1100, 1100])
  assert.equal(by(1).rival.pilot.id, 3)
  // Crew times are often entered by hand, so they are no photo finish and no duel.
  assert.deepEqual(league.close, [])
  assert.equal(by(3).title.key, 'podium')
  assert.equal(league.largest.count, 3)
  assert.doesNotMatch(JSON.stringify({ stories, league }), /private/)
})

test('honours are the medals awarded within the season in Moscow, known ones only', () => {
  const medals = [
    { medal: 'nascar_champion', awarded_at: '2026-12-03T10:00:00Z' }, { medal: 'acc_s1_champion', awarded_at: '2025-12-31T21:00:00Z' },
    { medal: 'acc_s2_champion', awarded_at: '2026-12-31T21:00:00Z' }, { medal: 'unknown_medal', awarded_at: '2026-12-03T10:00:00Z' }
  ]
  const { stories } = build([race(1, [row(1), row(2)])], { users: [{ ...users[0], medals }, users[1]] })
  assert.deepEqual(stories.map(s => s.honours), [['acc_s1_champion', 'nascar_champion'], []])
})

test('every title has its texts in both languages', async () => {
  const { default: copy } = await import('../src/pages/wrapped/copy.js')
  const source = readFileSync(new URL('../scripts/wrapped.mjs', import.meta.url), 'utf8')
  const keys = [...new Set([...source.matchAll(/key: '(\w+)'/g)].map(m => m[1]))].sort()
  for (const lang of ['ru', 'en']) {
    assert.deepEqual(Object.keys(copy[lang].titles).sort(), keys)
    assert.deepEqual(Object.keys(copy[lang].reasons).sort(), keys)
    assert.deepEqual(Object.keys(copy[lang].thresholds).sort(), keys.filter(k => k !== 'spark' && k !== 'racer'))
  }
})

test('a link page replaces the common description, escapes names and skips a missing picture', () => {
  const html = '<head><title>Site</title><meta name="description" content="a" />\n<meta property="og:title" content="Site" /></head>'
  const page = describe(html, { title: 'A "$&" <b>', text: 'T', url: 'https://x/wrapped/2026/1', image: 'https://x/1.png' })
  assert.equal(page.match(/og:title/g).length, 1)
  assert.ok(page.includes('content="A &quot;$&amp;&quot; &lt;b&gt;"'))
  assert.doesNotMatch(page, /<b>|Site/)
  assert.match(page, /og:image" content="https:\/\/x\/1\.png"/)
  assert.doesNotMatch(describe(html, { title: 'A', text: 'T', url: 'u', image: false }), /og:image|twitter/)
})

test('links carry the season and the home page shows it until the end of January in Moscow', async () => {
  globalThis.__WRAPPED_YEAR__ = 2026
  globalThis.__WRAPPED_PILOTS__ = [23]
  const { hasStory, link, onHome } = await import('../src/pages/wrapped/release.js')
  assert.equal(link(), '/wrapped/2026')
  assert.equal(link(23), '/wrapped/2026/23')
  assert.equal(link(23, 2025), '/wrapped/2025/23')
  assert.deepEqual([hasStory(23), hasStory(24), hasStory(undefined)], [true, false, false])
  assert.equal(onHome(Date.parse('2026-12-20T00:00:00Z')), true)
  assert.equal(onHome(Date.parse('2027-01-31T20:59:00Z')), true)
  assert.equal(onHome(Date.parse('2027-01-31T21:00:01Z')), false)
  assert.equal(onHome(Date.now(), null), false)
})

test('neighbouring slides never share a ground, whichever of them a story has', () => {
  const optional = ['favorites', 'best', 'rival', 'trend', 'honours']
  for (let mask = 0; mask < 32; mask++) {
    const slides = ['cover', 'distance', ...optional.filter((_, i) => mask >> i & 1), 'title']
    const grounds = scenes('slash', slides).map(s => s.ground.bg)
    grounds.forEach((bg, i) => assert.notEqual(bg, grounds[i - 1], slides.join()))
    assert.ok(scenes('white', slides).every(Boolean))
  }
})
