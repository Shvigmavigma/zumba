import { mkdir, writeFile, readdir, unlink } from 'node:fs/promises'
import { drawPreviews } from './previews.mjs'
import { wrapped } from './wrapped.mjs'

const year = Number(process.argv[2])
const api = (process.argv[3] || 'http://localhost:8000/api').replace(/\/$/, '')
const exclude = (process.env.WRAPPED_EXCLUDE || '').split(',').filter(Boolean).map(Number)
if (!Number.isInteger(year) || year < 2020 || year > 9999 || exclude.some(id => !Number.isSafeInteger(id))) {
  throw new Error('Usage: pnpm wrapped YEAR [API_BASE]. WRAPPED_EXCLUDE must contain comma-separated pilot IDs.')
}

async function get(path) {
  const response = await fetch(api + path, { signal: AbortSignal.timeout(60000) })
  if (!response.ok) throw new Error(path + ' HTTP ' + response.status)
  return response.json()
}

async function all(path) {
  const records = new Map()
  for (let offset = 0; ; offset += 100) {
    const page = await get(path + '&limit=100&offset=' + offset)
    if (!Array.isArray(page)) throw new Error('Expected list from ' + path)
    for (const item of page) {
      if (records.has(item.id)) throw new Error('Pagination changed during snapshot. Retry when results are stable.')
      records.set(item.id, item)
    }
    if (page.length < 100) return [...records.values()]
  }
}

const [users, races, assets] = await Promise.all([
  all('/users/pilots?sort=alpha_asc'),
  all('/races?status_filter=past&include_championship=true'),
  get('/race-assets')
])
const { stories, league } = wrapped({ year, users, races, carIds: assets.car_model_ids, exclude })
if (!stories.length) throw new Error('No eligible results for ' + year + '. Existing snapshot preserved.')

// Generate before the static build. Every season has its own directory: earlier ones stay
// as they are, and only obsolete stories of this season are deleted.
const target = new URL(`../public/wrapped-data/${year}/`, import.meta.url)
await mkdir(target, { recursive: true })
const stale = new Set((await readdir(target)).filter(name => /^\d+\.(json|png)$/.test(name)))
for (const story of stories) {
  const name = story.pilot.id + '.json'
  await writeFile(new URL(name, target), JSON.stringify(story))
  stale.delete(name)
}
// Old pictures go first: a wrong preview is worse than the common one.
for (const name of stale) await unlink(new URL(name, target))
await writeFile(new URL('league.json', target), JSON.stringify(league))
console.log(year, { races: league.races, pilots: stories.length, laps: league.laps,
  previews: await drawPreviews({ stories, league, target }).catch(error => 'skipped: ' + error.message),
  short: stories.filter(s => s.short).length, unknownDistance: stories.filter(s => !s.km).length })
